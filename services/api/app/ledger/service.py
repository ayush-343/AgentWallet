"""
Budget Ledger Service managing transactional reservations, releases, and captures.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.models import BudgetLedgerEntry, Policy
from app.domain import clock
from app.domain.enums import ActorType, AggregateType, LedgerEntryStatus, LedgerKind
from app.repositories.ledger_repo import LedgerRepository
from app.repositories.policy_repo import PolicyRepository
from app.repositories.wallet_repo import lock_wallet


class InsufficientBudgetError(Exception):
    """Raised when a purchase does not fit the total, daily or envelope limit."""


class InvalidLedgerStateError(Exception):
    """Raised when an invalid ledger transition is attempted."""

    pass


@dataclass(frozen=True)
class EnvelopeBudgetState:
    id: uuid.UUID
    category_code: str
    name: str
    allocated_paise: int
    recurring_period: str
    per_tx_limit_paise: int
    auto_approve_threshold_paise: int
    spent_paise: int
    reserved_paise: int
    committed_paise: int
    available_paise: int
    is_active: bool


@dataclass(frozen=True)
class BudgetState:
    policy_id: uuid.UUID
    total_limit_paise: int
    daily_limit_paise: int
    per_transaction_limit_paise: int
    total_reserved_paise: int
    total_captured_paise: int
    total_committed_paise: int
    available_budget_paise: int
    daily_spent_paise: int
    daily_remaining_paise: int
    envelopes: list[EnvelopeBudgetState] = field(default_factory=list)


class LedgerService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.ledger_repo = LedgerRepository(session)
        self.policy_repo = PolicyRepository(session)
        self.audit_service = AuditService(session)

    async def get_budget_state(
        self, policy_id: uuid.UUID, target_date: date | None = None
    ) -> BudgetState:
        """Derive complete budget status for a policy."""
        policy = await self.policy_repo.get_by_id(policy_id)
        if not policy:
            raise ValueError(f"Policy {policy_id} not found")

        summary = await self.ledger_repo.get_summary(policy.user_id, policy.envelopes, target_date)
        committed = summary.total_committed_paise
        available = max(0, policy.total_limit_paise - committed)
        daily_remaining = max(0, policy.daily_limit_paise - summary.daily_spent_paise)

        envelopes_state: list[EnvelopeBudgetState] = []
        for env in policy.envelopes:
            spent = summary.category_spent_paise.get(env.category_code, 0)
            reserved = summary.category_reserved_paise.get(env.category_code, 0)
            env_committed = spent + reserved
            env_avail = max(0, env.allocated_paise - env_committed)
            envelopes_state.append(
                EnvelopeBudgetState(
                    id=env.id,
                    category_code=env.category_code,
                    name=env.name,
                    allocated_paise=env.allocated_paise,
                    recurring_period=env.recurring_period,
                    per_tx_limit_paise=env.per_tx_limit_paise,
                    auto_approve_threshold_paise=env.auto_approve_threshold_paise,
                    spent_paise=spent,
                    reserved_paise=reserved,
                    committed_paise=env_committed,
                    available_paise=env_avail,
                    is_active=env.is_active,
                )
            )

        return BudgetState(
            policy_id=policy.id,
            total_limit_paise=policy.total_limit_paise,
            daily_limit_paise=policy.daily_limit_paise,
            per_transaction_limit_paise=policy.per_transaction_limit_paise,
            total_reserved_paise=summary.total_reserved_paise,
            total_captured_paise=summary.total_captured_paise,
            total_committed_paise=committed,
            available_budget_paise=available,
            daily_spent_paise=summary.daily_spent_paise,
            daily_remaining_paise=daily_remaining,
            envelopes=envelopes_state,
        )

    async def _over_limit(
        self, policy: Policy, amount_paise: int, category: str | None
    ) -> InsufficientBudgetError | None:
        """The first limit this amount would break, or None if it fits."""
        summary = await self.ledger_repo.get_summary(policy.user_id, policy.envelopes)
        amount = f"₹{amount_paise / 100:,.2f}"

        available = policy.total_limit_paise - summary.total_committed_paise
        if amount_paise > available:
            return InsufficientBudgetError(
                f"Insufficient available budget. Requested: {amount}, "
                f"available: ₹{available / 100:,.2f} of ₹{policy.total_limit_paise / 100:,.2f}."
            )
        daily_remaining = policy.daily_limit_paise - summary.daily_spent_paise
        if amount_paise > daily_remaining:
            return InsufficientBudgetError(
                f"Daily limit exceeded. Requested: {amount}, "
                f"left today: ₹{daily_remaining / 100:,.2f}."
            )
        for envelope in policy.envelopes:
            if envelope.category_code != category or not envelope.is_active:
                continue
            left = envelope.allocated_paise - summary.get_category_committed_paise(category)
            if amount_paise > left:
                return InsufficientBudgetError(
                    f"The '{envelope.name}' envelope has ₹{left / 100:,.2f} left, "
                    f"which does not cover {amount}."
                )
        return None

    async def reserve_budget(
        self,
        policy_id: uuid.UUID,
        proposal_id: uuid.UUID,
        amount_paise: int,
        category: str | None = None,
        actor_type: ActorType | str = ActorType.POLICY_ENGINE,
        actor_id: str | None = None,
        correlation_id: str | None = None,
    ) -> BudgetLedgerEntry:
        """
        Reserve budget for an approved proposal, under the wallet lock.
        The limits are those of the active policy, which may be newer than `policy_id`.
        """
        if amount_paise <= 0:
            raise ValueError("Amount must be positive integer paise")

        # 1. Lock the wallet, then read the limits
        policy = await self.policy_repo.get_by_id(policy_id)
        if not policy:
            raise ValueError(f"Policy {policy_id} not found")
        await lock_wallet(self.session, policy.user_id)
        policy = await self.policy_repo.get_active_by_user(policy.user_id) or policy

        # 2. Check for existing active reservation (idempotency)
        existing = await self.ledger_repo.get_active_reservation(proposal_id)
        if existing:
            return existing

        # 3. Check the limits against what is committed now
        if problem := await self._over_limit(policy, amount_paise, category):
            raise problem

        # 4. Create active reservation entry
        entry = BudgetLedgerEntry(
            policy_id=policy_id,
            proposal_id=proposal_id,
            category=category,
            kind=LedgerKind.RESERVE,
            amount_paise=amount_paise,
            effective_date=clock.today(),
            status=LedgerEntryStatus.ACTIVE,
        )
        await self.ledger_repo.create(entry)

        # 5. Emit audit event
        await self.audit_service.log_event(
            user_id=policy.user_id,
            aggregate_type=AggregateType.LEDGER,
            aggregate_id=str(entry.id),
            event_type="BUDGET_RESERVED",
            actor_type=actor_type,
            actor_id=actor_id,
            correlation_id=correlation_id,
            payload={
                "policy_id": str(policy_id),
                "proposal_id": str(proposal_id),
                "category": category,
                "amount_paise": amount_paise,
                "kind": LedgerKind.RESERVE,
                "status": LedgerEntryStatus.ACTIVE,
            },
        )

        return entry

    async def _lock_reservation(
        self, proposal_id: uuid.UUID
    ) -> tuple[BudgetLedgerEntry, Policy] | None:
        """
        Lock the wallet, then read the latest reservation, which may have just changed, and the
        policy whose limits apply now.
        """
        entry = await self.ledger_repo.get_latest(proposal_id, LedgerKind.RESERVE)
        policy = await self.policy_repo.get_by_id(entry.policy_id) if entry else None
        if not policy:
            return None
        await lock_wallet(self.session, policy.user_id)
        policy = await self.policy_repo.get_active_by_user(policy.user_id) or policy
        entry = await self.ledger_repo.get_latest(proposal_id, LedgerKind.RESERVE)
        return (entry, policy) if entry else None

    async def release_reservation(
        self,
        proposal_id: uuid.UUID,
        reason: str = "Proposal rejected or cancelled",
        actor_type: ActorType | str = ActorType.SYSTEM,
        actor_id: str | None = None,
        correlation_id: str | None = None,
    ) -> BudgetLedgerEntry | None:
        """
        Release an active budget reservation.
        """
        found = await self._lock_reservation(proposal_id)
        if not found or found[0].status != LedgerEntryStatus.ACTIVE:
            return None
        active_res, policy = found

        active_res.status = LedgerEntryStatus.RELEASED

        # Record release ledger record
        release_entry = BudgetLedgerEntry(
            policy_id=active_res.policy_id,
            proposal_id=proposal_id,
            category=active_res.category,
            kind=LedgerKind.RELEASE,
            amount_paise=active_res.amount_paise,
            effective_date=clock.today(),
            status=LedgerEntryStatus.RELEASED,
        )
        await self.ledger_repo.create(release_entry)

        await self.audit_service.log_event(
            user_id=policy.user_id,
            aggregate_type=AggregateType.LEDGER,
            aggregate_id=str(release_entry.id),
            event_type="BUDGET_RELEASED",
            actor_type=actor_type,
            actor_id=actor_id,
            correlation_id=correlation_id,
            payload={
                "proposal_id": str(proposal_id),
                "policy_id": str(active_res.policy_id),
                "category": active_res.category,
                "amount_paise": active_res.amount_paise,
                "reason": reason,
            },
        )

        return release_entry

    async def capture_reservation(
        self,
        proposal_id: uuid.UUID,
        amount_paise: int,
        actor_type: ActorType | str = ActorType.WEBHOOK,
        actor_id: str | None = None,
        correlation_id: str | None = None,
    ) -> BudgetLedgerEntry:
        """
        Turn a reservation into spending once the payment is confirmed. Safe to call twice.
        If the hold is already gone, the money has still left, so it is recorded and flagged.
        """
        found = await self._lock_reservation(proposal_id)
        if not found:
            raise InvalidLedgerStateError(
                f"No budget reservation was ever made for proposal {proposal_id}."
            )
        reservation, policy = found
        captured = await self.ledger_repo.get_latest(proposal_id, LedgerKind.CAPTURE)
        if captured:
            return captured

        is_late = reservation.status != LedgerEntryStatus.ACTIVE
        if is_late:
            problem = await self._over_limit(policy, amount_paise, reservation.category)
            await self.audit_service.log_event(
                user_id=policy.user_id,
                aggregate_type=AggregateType.LEDGER,
                aggregate_id=str(reservation.id),
                event_type="LATE_PAYMENT",
                actor_type=actor_type,
                actor_id=actor_id,
                correlation_id=correlation_id,
                payload={
                    "proposal_id": str(proposal_id),
                    "amount_paise": amount_paise,
                    "hold_ended_as": reservation.status,
                    "over_budget": str(problem) if problem else None,
                },
            )
        else:
            reservation.status = LedgerEntryStatus.CAPTURED

        # Record CAPTURE entry
        capture_entry = BudgetLedgerEntry(
            policy_id=reservation.policy_id,
            proposal_id=proposal_id,
            category=reservation.category,
            kind=LedgerKind.CAPTURE,
            amount_paise=amount_paise,
            # The day it passed the daily limit, so paying later does not move or double it.
            effective_date=clock.today() if is_late else reservation.effective_date,
            status=LedgerEntryStatus.CAPTURED,
        )
        await self.ledger_repo.create(capture_entry)

        await self.audit_service.log_event(
            user_id=policy.user_id,
            aggregate_type=AggregateType.LEDGER,
            aggregate_id=str(capture_entry.id),
            event_type="BUDGET_CAPTURED",
            actor_type=actor_type,
            actor_id=actor_id,
            correlation_id=correlation_id,
            payload={
                "proposal_id": str(proposal_id),
                "policy_id": str(reservation.policy_id),
                "category": reservation.category,
                "amount_paise": amount_paise,
                "kind": LedgerKind.CAPTURE,
                "status": LedgerEntryStatus.CAPTURED,
            },
        )

        return capture_entry
