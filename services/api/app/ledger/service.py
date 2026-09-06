"""
Budget Ledger Service managing transactional reservations, releases, and captures.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.models import BudgetLedgerEntry
from app.domain.enums import ActorType, AggregateType, LedgerEntryStatus, LedgerKind
from app.repositories.ledger_repo import LedgerRepository
from app.repositories.policy_repo import PolicyRepository

# Process-level concurrency lock for local/SQLite serialization
_policy_locks: dict[uuid.UUID, asyncio.Lock] = {}
_global_lock = asyncio.Lock()


async def _get_policy_lock(policy_id: uuid.UUID) -> asyncio.Lock:
    async with _global_lock:
        if policy_id not in _policy_locks:
            _policy_locks[policy_id] = asyncio.Lock()
        return _policy_locks[policy_id]


class InsufficientBudgetError(Exception):
    """Raised when available budget is less than the requested amount."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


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

        summary = await self.ledger_repo.get_summary_for_policy(policy_id, target_date)
        committed = summary.total_committed_paise
        available = max(0, policy.total_limit_paise - committed)
        daily_remaining = max(0, policy.daily_limit_paise - summary.daily_spent_paise)

        envelopes_state: list[EnvelopeBudgetState] = []
        for env in getattr(policy, "envelopes", []):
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
        Atomically reserve budget for an approved proposal under row locking.
        """
        if amount_paise <= 0:
            raise ValueError("Amount must be positive integer paise")

        lock = await _get_policy_lock(policy_id)
        async with lock:
            # 1. Acquire row lock on policy in DB
            policy = await self.policy_repo.lock_for_update(policy_id)
            if not policy:
                raise ValueError(f"Policy {policy_id} not found")

            # 2. Check for existing active reservation (idempotency)
            existing = await self.ledger_repo.get_active_reservation(proposal_id)
            if existing:
                return existing

            # 3. Calculate currently committed spend inside lock
            summary = await self.ledger_repo.get_summary_for_policy(policy_id)
            available = policy.total_limit_paise - summary.total_committed_paise

            if amount_paise > available:
                raise InsufficientBudgetError(
                    f"Insufficient available budget. Requested: ₹{amount_paise / 100:.2f}, "
                    f"Available: ₹{available / 100:.2f}",
                    details={
                        "requested_paise": amount_paise,
                        "available_paise": available,
                        "total_limit_paise": policy.total_limit_paise,
                        "total_committed_paise": summary.total_committed_paise,
                    },
                )

            daily_remaining = policy.daily_limit_paise - summary.daily_spent_paise
            if amount_paise > daily_remaining:
                raise InsufficientBudgetError(
                    f"Daily limit exceeded. Requested: ₹{amount_paise / 100:.2f}, "
                    f"Daily remaining: ₹{daily_remaining / 100:.2f}",
                    details={
                        "requested_paise": amount_paise,
                        "daily_remaining_paise": daily_remaining,
                        "daily_limit_paise": policy.daily_limit_paise,
                    },
                )

            # 4. Create active reservation entry
            entry = BudgetLedgerEntry(
                policy_id=policy_id,
                proposal_id=proposal_id,
                category=category,
                kind=LedgerKind.RESERVE,
                amount_paise=amount_paise,
                effective_date=date.today(),
                status=LedgerEntryStatus.ACTIVE,
            )
            await self.ledger_repo.create(entry)

            # 5. Emit audit event
            await self.audit_service.log_event(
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
        active_res = await self.ledger_repo.get_active_reservation(proposal_id)
        if not active_res:
            return None

        lock = await _get_policy_lock(active_res.policy_id)
        async with lock:
            # Lock policy to serialize budget modifications
            await self.policy_repo.lock_for_update(active_res.policy_id)

            active_res.status = LedgerEntryStatus.RELEASED

            # Record release ledger record
            release_entry = BudgetLedgerEntry(
                policy_id=active_res.policy_id,
                proposal_id=proposal_id,
                category=active_res.category,
                kind=LedgerKind.RELEASE,
                amount_paise=active_res.amount_paise,
                effective_date=date.today(),
                status=LedgerEntryStatus.RELEASED,
            )
            await self.ledger_repo.create(release_entry)

            await self.audit_service.log_event(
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
        Convert active reservation into captured spend upon confirmed payment.
        """
        active_res = await self.ledger_repo.get_active_reservation(proposal_id)
        if not active_res:
            raise InvalidLedgerStateError(
                f"No active budget reservation found for proposal {proposal_id} to capture."
            )

        lock = await _get_policy_lock(active_res.policy_id)
        async with lock:
            # Lock policy row
            await self.policy_repo.lock_for_update(active_res.policy_id)

            # Mark reserve as CAPTURED
            active_res.status = LedgerEntryStatus.CAPTURED

            # Record CAPTURE entry
            capture_entry = BudgetLedgerEntry(
                policy_id=active_res.policy_id,
                proposal_id=proposal_id,
                category=active_res.category,
                kind=LedgerKind.CAPTURE,
                amount_paise=amount_paise,
                effective_date=date.today(),
                status=LedgerEntryStatus.CAPTURED,
            )
            await self.ledger_repo.create(capture_entry)

            await self.audit_service.log_event(
                aggregate_type=AggregateType.LEDGER,
                aggregate_id=str(capture_entry.id),
                event_type="BUDGET_CAPTURED",
                actor_type=actor_type,
                actor_id=actor_id,
                correlation_id=correlation_id,
                payload={
                    "proposal_id": str(proposal_id),
                    "policy_id": str(active_res.policy_id),
                    "category": active_res.category,
                    "amount_paise": amount_paise,
                    "kind": LedgerKind.CAPTURE,
                    "status": LedgerEntryStatus.CAPTURED,
                },
            )

            return capture_entry

