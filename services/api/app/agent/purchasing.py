"""
Checks a purchase against the policy, and submits it. No language model takes part in either.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.order import Order
from app.audit.service import AuditService
from app.db.models import (
    AgentApiKey,
    AgentRun,
    CatalogItem,
    Policy,
    PolicyEvaluation,
    Proposal,
    User,
)
from app.domain import clock
from app.domain.enums import (
    ActorType,
    AgentRunState,
    AggregateType,
    PolicyDecision,
    PolicyStatus,
    ProposalState,
)
from app.ledger.service import LedgerService
from app.policy_engine import (
    CategoryEnvelopeSnapshot,
    EvaluationResult,
    LedgerSummarySnapshot,
    NormalizedProposal,
    PolicySnapshot,
    evaluate_policy,
)
from app.policy_engine.explanations import explain_decision
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.ledger_repo import LedgerRepository
from app.repositories.policy_repo import PolicyRepository
from app.repositories.price_repo import PriceRepository
from app.repositories.proposal_repo import ProposalRepository
from app.repositories.wallet_repo import lock_wallet

NEXT_STATE = {
    PolicyDecision.APPROVE: ProposalState.APPROVED,
    PolicyDecision.REQUIRE_APPROVAL: ProposalState.PENDING_APPROVAL,
    PolicyDecision.DENY: ProposalState.DENIED,
}


@dataclass(frozen=True)
class Checked:
    """What the policy says about buying an item."""

    item: CatalogItem
    quantity: int
    result: EvaluationResult
    rule_trace: list[dict[str, Any]]

    @property
    def amount_paise(self) -> int:
        return self.item.amount_paise * self.quantity

    @property
    def decision(self) -> PolicyDecision:
        return self.result.decision

    @property
    def explanations(self) -> list[str]:
        return explain_decision(self.decision, self.rule_trace)


@dataclass(frozen=True)
class Submitted(Checked):
    """A purchase that was proposed and decided."""

    proposal: Proposal


class Purchasing:
    """Buying on behalf of one run."""

    def __init__(
        self,
        session: AsyncSession,
        user: User,
        policy: Policy,
        run: AgentRun,
        agent_key: AgentApiKey | None = None,
        is_price_surge: bool = False,
    ) -> None:
        self.session = session
        self.user = user
        self.policy = policy
        self.run = run
        self.agent_key = agent_key
        self.is_price_surge = is_price_surge
        self.policy_repo = PolicyRepository(session)
        self.ledger_repo = LedgerRepository(session)
        self.price_repo = PriceRepository(session)
        self.proposal_repo = ProposalRepository(session)
        self.audit = AuditService(session)

    async def items(self) -> Sequence[CatalogItem]:
        return await CatalogRepository(self.session).list_all()

    async def balances(self) -> LedgerSummarySnapshot:
        return await self.ledger_repo.get_summary(self.user.id, self.policy.envelopes)

    async def check(self, item: CatalogItem, order: Order) -> Checked:
        """What the policy would decide right now. Saves nothing and holds no money."""
        return await self._check(item, order, "", uuid.uuid4())

    async def submit(self, item: CatalogItem, order: Order, reason: str) -> Submitted:
        """Propose a purchase, decide it, and set the money aside if it is approved."""
        proposal = Proposal(
            run_id=self.run.id,
            policy_id=self.policy.id,
            user_id=self.user.id,
            catalog_item_id=item.id,
            item_snapshot={
                "id": item.id,
                "name": item.name,
                "category": item.category,
                "merchant_id": item.merchant_id,
                "merchant_name": item.merchant_name,
                "amount_paise": item.amount_paise,
                "currency": item.currency,
                "trust_inputs": item.trust_inputs,
            },
            purpose_snapshot=order.what[:255],
            quantity=order.quantity,
            amount_paise=item.amount_paise * order.quantity,
            currency=item.currency,
            agent_rationale=reason,
            state=ProposalState.SUBMITTED,
        )
        self.session.add(proposal)
        await self.session.flush()
        await self._log(
            AggregateType.PROPOSAL,
            proposal.id,
            "PROPOSAL_CREATED",
            ActorType.AGENT,
            self.user.id,
            {
                "proposal_id": str(proposal.id),
                "item_id": item.id,
                "quantity": proposal.quantity,
                "amount_paise": proposal.amount_paise,
                "purpose": proposal.purpose_snapshot,
            },
        )

        # The lock comes first, so neither the balance nor the policy can change between the
        # decision and the reservation.
        await lock_wallet(self.session, self.user.id)
        await self.policy_repo.get_by_id(self.policy.id)
        checked = await self._check(item, order, reason, proposal.id)
        await self.price_repo.record(item, clock.today())

        result = checked.result
        evaluation = PolicyEvaluation(
            proposal_id=proposal.id,
            policy_id=self.policy.id,
            policy_version=self.policy.version,
            decision=result.decision.value,
            reason_codes=[code.value for code in result.reason_codes],
            risk_score=result.risk_score,
            trust_score=result.trust_score,
            rule_trace=checked.rule_trace,
            input_snapshot=result.input_snapshot,
        )
        self.session.add(evaluation)
        await self.session.flush()
        await self._log(
            AggregateType.EVALUATION,
            evaluation.id,
            "POLICY_EVALUATED",
            ActorType.POLICY_ENGINE,
            self.policy.id,
            {
                "proposal_id": str(proposal.id),
                "decision": evaluation.decision,
                "reason_codes": evaluation.reason_codes,
                "trust_score": result.trust_score,
                "risk_score": result.risk_score,
            },
        )

        proposal.state = NEXT_STATE[result.decision]
        if result.decision == PolicyDecision.APPROVE:
            await LedgerService(self.session).reserve_budget(
                policy_id=self.policy.id,
                proposal_id=proposal.id,
                amount_paise=proposal.amount_paise,
                category=item.category,
                actor_type=ActorType.POLICY_ENGINE,
                correlation_id=self.run.correlation_id,
            )
        self.run.state = AgentRunState.EVALUATED
        # Releases the wallet. A model may think again after a denial, and nobody should wait.
        await self.session.commit()
        return Submitted(item, order.quantity, result, checked.rule_trace, proposal)

    async def _log(
        self,
        kind: AggregateType,
        subject: uuid.UUID,
        event: str,
        actor: ActorType,
        actor_id: uuid.UUID,
        payload: dict[str, Any],
    ) -> None:
        await self.audit.log_event(
            user_id=self.user.id,
            aggregate_type=kind,
            aggregate_id=str(subject),
            event_type=event,
            actor_type=actor,
            actor_id=str(actor_id),
            correlation_id=self.run.correlation_id,
            payload=payload,
        )

    async def _check(
        self, item: CatalogItem, order: Order, reason: str, proposal_id: uuid.UUID
    ) -> Checked:
        usual_price = await self.price_repo.usual_price(item.id, clock.today())
        trust_inputs = item.trust_inputs or {}
        result = evaluate_policy(
            policy=self._policy_snapshot(),
            proposal=NormalizedProposal(
                proposal_id=proposal_id,
                catalog_item_id=item.id,
                item_name=item.name,
                category=item.category,
                merchant_id=item.merchant_id,
                merchant_name=item.merchant_name,
                amount_paise=item.amount_paise * order.quantity,
                currency=item.currency,
                purpose=order.what,
                agent_rationale=reason,
                merchant_purchases=await self.proposal_repo.count_paid(
                    self.user.id, item.merchant_id
                ),
                is_verified_merchant=trust_inputs.get("is_verified_merchant", False),
                is_high_risk_category=trust_inputs.get("is_high_risk_category", False),
                # Compared with the amount, so it has to be for the same number of items
                usual_price_paise=usual_price and usual_price * order.quantity,
                agent_reported_surge=self.is_price_surge,
                user_requested_review=order.ask_first,
                agent_allowed_categories=(
                    self.agent_key.allowed_categories if self.agent_key else None
                ),
                agent_max_tx_amount_paise=(
                    self.agent_key.max_tx_amount_paise if self.agent_key else None
                ),
            ),
            ledger=await self.balances(),
            evaluation_time=datetime.now(UTC),
        )
        rule_trace = [
            {
                "rule_name": rule.rule_name,
                "passed": rule.passed,
                "decision": rule.decision.value,
                "reason_code": rule.reason_code.value if rule.reason_code else None,
                "details": rule.details,
            }
            for rule in result.rule_trace
        ]
        return Checked(item, order.quantity, result, rule_trace)

    def _policy_snapshot(self) -> PolicySnapshot:
        policy = self.policy
        return PolicySnapshot(
            id=policy.id,
            user_id=policy.user_id,
            name=policy.name,
            version=policy.version,
            status=PolicyStatus(policy.status),
            purpose=policy.purpose,
            currency=policy.currency,
            total_limit_paise=policy.total_limit_paise,
            daily_limit_paise=policy.daily_limit_paise,
            per_transaction_limit_paise=policy.per_transaction_limit_paise,
            approval_threshold_paise=policy.approval_threshold_paise,
            allowed_categories=policy.allowed_categories,
            blocked_categories=policy.blocked_categories,
            allowed_merchant_ids=policy.allowed_merchant_ids,
            new_merchant_requires_approval=policy.new_merchant_requires_approval,
            min_trust_score_auto_approve=policy.min_trust_score_auto_approve,
            expires_at=policy.expires_at,
            rule_snapshot=policy.rule_snapshot,
            envelopes=[
                CategoryEnvelopeSnapshot(
                    category_code=envelope.category_code,
                    name=envelope.name,
                    allocated_paise=envelope.allocated_paise,
                    recurring_period=envelope.recurring_period,
                    per_tx_limit_paise=envelope.per_tx_limit_paise,
                    auto_approve_threshold_paise=envelope.auto_approve_threshold_paise,
                    is_active=envelope.is_active,
                )
                for envelope in policy.envelopes
            ],
        )
