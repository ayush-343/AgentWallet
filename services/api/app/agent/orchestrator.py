"""
Agent Orchestrator managing request intake, proposal generation,
policy evaluation, and budget holds.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.catalog import MockCatalogAdapter
from app.agent.providers.base import BaseLLMProvider
from app.agent.providers.deterministic import DeterministicLLMProvider
from app.audit.service import AuditService
from app.db.models import AgentApiKey, AgentRun, Policy, PolicyEvaluation, Proposal, User
from app.domain import clock
from app.domain.enums import (
    ActorType,
    AgentRunState,
    AggregateType,
    PolicyDecision,
    PolicyStatus,
    ProposalState,
    ReasonCode,
)
from app.ledger.service import LedgerService
from app.policy_engine import (
    CategoryEnvelopeSnapshot,
    EvaluationResult,
    NormalizedProposal,
    PolicySnapshot,
    evaluate_policy,
)
from app.policy_engine.explanations import explain_decision
from app.repositories.ledger_repo import LedgerRepository
from app.repositories.policy_repo import PolicyRepository
from app.repositories.price_repo import PriceRepository
from app.repositories.proposal_repo import ProposalRepository
from app.repositories.wallet_repo import lock_wallet


@dataclass(frozen=True)
class OrchestrationOutcome:
    run_id: uuid.UUID
    proposal_id: uuid.UUID
    state: ProposalState
    decision: PolicyDecision
    reason_codes: list[ReasonCode]
    explanations: list[str]
    risk_score: int
    trust_score: int
    next_action: str
    amount_paise: int
    currency: str
    item_name: str
    merchant_name: str
    agent_rationale: str
    rule_trace: list[dict[str, Any]]
    category: str | None = None


class AgentOrchestrator:
    def __init__(
        self,
        session: AsyncSession,
        llm_provider: BaseLLMProvider | None = None,
    ) -> None:
        self.session = session
        self.policy_repo = PolicyRepository(session)
        self.proposal_repo = ProposalRepository(session)
        self.ledger_repo = LedgerRepository(session)
        self.price_repo = PriceRepository(session)
        self.ledger_service = LedgerService(session)
        self.audit_service = AuditService(session)
        self.catalog_adapter = MockCatalogAdapter(session)
        self.llm_provider = llm_provider or DeterministicLLMProvider()

    async def execute_run(
        self,
        user: User,
        policy_id: uuid.UUID,
        request_text: str,
        catalog_item_id: str | None = None,
        correlation_id: str | None = None,
        agent_key: AgentApiKey | None = None,
        is_price_surge: bool = False,
    ) -> OrchestrationOutcome:
        corr_id = correlation_id or f"corr-{uuid.uuid4()}"

        # 1. Fetch Policy
        policy = await self.policy_repo.get_by_id_and_user(policy_id, user.id)
        if not policy:
            raise ValueError(f"Policy {policy_id} not found or not owned by user.")

        # 2. Initialize AgentRun (CREATED)
        agent_run = AgentRun(
            user_id=user.id,
            policy_id=policy.id,
            agent_key_id=agent_key.id if agent_key else None,
            input_text=request_text,
            provider="deterministic",
            state=AgentRunState.CREATED,
            correlation_id=corr_id,
        )

        self.session.add(agent_run)
        await self.session.flush()

        await self.audit_service.log_event(
            user_id=user.id,
            aggregate_type=AggregateType.AGENT_RUN,
            aggregate_id=str(agent_run.id),
            event_type="RUN_CREATED",
            actor_type=ActorType.AGENT,
            actor_id=str(user.id),
            correlation_id=corr_id,
            payload={"request": request_text, "policy_id": str(policy.id)},
        )
        # Saved before the model is asked. That can take seconds, and the wallet must not stay
        # locked meanwhile. It also means a run that fails is still on record.
        await self.session.commit()

        user_id, run_id = user.id, agent_run.id
        try:
            return await self._propose_and_decide(
                user, policy, agent_run, catalog_item_id, agent_key, is_price_surge
            )
        except Exception as err:
            await self.session.rollback()
            await self._mark_failed(user_id, run_id, err, corr_id)
            raise

    async def _mark_failed(
        self, user_id: uuid.UUID, run_id: uuid.UUID, err: Exception, correlation_id: str
    ) -> None:
        run = await self.session.get_one(AgentRun, run_id)
        run.state = AgentRunState.FAILED
        await self.audit_service.log_event(
            user_id=user_id,
            aggregate_type=AggregateType.AGENT_RUN,
            aggregate_id=str(run_id),
            event_type="RUN_FAILED",
            actor_type=ActorType.SYSTEM,
            correlation_id=correlation_id,
            payload={"error": str(err) if isinstance(err, ValueError) else type(err).__name__},
        )
        await self.session.commit()

    async def _propose_and_decide(
        self,
        user: User,
        policy: Policy,
        agent_run: AgentRun,
        catalog_item_id: str | None,
        agent_key: AgentApiKey | None,
        is_price_surge: bool,
    ) -> OrchestrationOutcome:
        """Turn a saved run into a proposal, and decide what happens to it."""
        request_text, corr_id = agent_run.input_text, agent_run.correlation_id

        # 3. Intent Parsing (INTENT_PARSED)
        intent = await self.llm_provider.parse_intent(request_text)
        agent_run.state = AgentRunState.INTENT_PARSED
        await self.session.flush()

        # 4. Catalog Selection (ITEM_SELECTED)
        selected_item_id = catalog_item_id or intent.preferred_item_id
        catalog_item = await self.catalog_adapter.find_matching_item(
            preferred_id=selected_item_id,
            category=intent.category_hint,
        )
        if not catalog_item:
            raise ValueError("Catalog item not found for intent")

        agent_run.state = AgentRunState.ITEM_SELECTED
        await self.session.flush()

        # 5. Create Proposal (PROPOSAL_CREATED)
        item_snapshot = {
            "id": catalog_item.id,
            "name": catalog_item.name,
            "category": catalog_item.category,
            "merchant_id": catalog_item.merchant_id,
            "merchant_name": catalog_item.merchant_name,
            "amount_paise": catalog_item.amount_paise,
            "currency": catalog_item.currency,
            "trust_inputs": catalog_item.trust_inputs,
        }

        proposal = Proposal(
            run_id=agent_run.id,
            policy_id=policy.id,
            user_id=user.id,
            catalog_item_id=catalog_item.id,
            item_snapshot=item_snapshot,
            purpose_snapshot=intent.purpose,
            amount_paise=catalog_item.amount_paise,
            currency=catalog_item.currency,
            agent_rationale=intent.agent_rationale,
            state=ProposalState.SUBMITTED,
        )
        self.session.add(proposal)
        await self.session.flush()

        agent_run.state = AgentRunState.PROPOSAL_CREATED
        await self.session.flush()

        await self.audit_service.log_event(
            user_id=user.id,
            aggregate_type=AggregateType.PROPOSAL,
            aggregate_id=str(proposal.id),
            event_type="PROPOSAL_CREATED",
            actor_type=ActorType.AGENT,
            actor_id=str(user.id),
            correlation_id=corr_id,
            payload={
                "proposal_id": str(proposal.id),
                "item_id": catalog_item.id,
                "amount_paise": catalog_item.amount_paise,
                "purpose": intent.purpose,
            },
        )

        # 6. Policy Evaluation. The lock comes first, so neither the balance nor the policy can
        # change between the decision and the reservation.
        await lock_wallet(self.session, user.id)
        await self.policy_repo.get_by_id(policy.id)
        eval_time = datetime.now(UTC)
        ledger_snapshot = await self.ledger_repo.get_summary(user.id, policy.envelopes)

        envelope_snapshots = [
            CategoryEnvelopeSnapshot(
                category_code=e.category_code,
                name=e.name,
                allocated_paise=e.allocated_paise,
                recurring_period=e.recurring_period,
                per_tx_limit_paise=e.per_tx_limit_paise,
                auto_approve_threshold_paise=e.auto_approve_threshold_paise,
                is_active=e.is_active,
            )
            for e in getattr(policy, "envelopes", [])
        ]

        policy_snapshot = PolicySnapshot(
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
            envelopes=envelope_snapshots,
        )

        today = clock.today()
        usual_price = await self.price_repo.usual_price(catalog_item.id, today)
        await self.price_repo.record(catalog_item, today)

        trust_inputs = catalog_item.trust_inputs or {}
        agent_allowed_cats = agent_key.allowed_categories if agent_key else None
        agent_max_cap = agent_key.max_tx_amount_paise if agent_key else None

        normalized_prop = NormalizedProposal(
            proposal_id=proposal.id,
            catalog_item_id=catalog_item.id,
            item_name=catalog_item.name,
            category=catalog_item.category,
            merchant_id=catalog_item.merchant_id,
            merchant_name=catalog_item.merchant_name,
            amount_paise=catalog_item.amount_paise,
            currency=catalog_item.currency,
            purpose=intent.purpose,
            agent_rationale=intent.agent_rationale,
            merchant_purchases=await self.proposal_repo.count_paid(
                user.id, catalog_item.merchant_id
            ),
            is_verified_merchant=trust_inputs.get("is_verified_merchant", False),
            is_high_risk_category=trust_inputs.get("is_high_risk_category", False),
            usual_price_paise=usual_price,
            agent_reported_surge=is_price_surge,
            user_requested_review=intent.user_requested_review,
            agent_allowed_categories=agent_allowed_cats,
            agent_max_tx_amount_paise=agent_max_cap,
        )

        eval_result: EvaluationResult = evaluate_policy(
            policy=policy_snapshot,
            proposal=normalized_prop,
            ledger=ledger_snapshot,
            evaluation_time=eval_time,
        )

        # 7. Record Policy Evaluation Entity
        rule_trace_dicts = [
            {
                "rule_name": r.rule_name,
                "passed": r.passed,
                "decision": r.decision.value,
                "reason_code": r.reason_code.value if r.reason_code else None,
                "details": r.details,
            }
            for r in eval_result.rule_trace
        ]

        policy_eval_record = PolicyEvaluation(
            proposal_id=proposal.id,
            policy_id=policy.id,
            policy_version=policy.version,
            decision=eval_result.decision.value,
            reason_codes=[rc.value for rc in eval_result.reason_codes],
            risk_score=eval_result.risk_score,
            trust_score=eval_result.trust_score,
            rule_trace=rule_trace_dicts,
            input_snapshot=eval_result.input_snapshot,
        )
        self.session.add(policy_eval_record)
        await self.session.flush()

        agent_run.state = AgentRunState.EVALUATED
        await self.session.flush()

        await self.audit_service.log_event(
            user_id=user.id,
            aggregate_type=AggregateType.EVALUATION,
            aggregate_id=str(policy_eval_record.id),
            event_type="POLICY_EVALUATED",
            actor_type=ActorType.POLICY_ENGINE,
            actor_id=str(policy.id),
            correlation_id=corr_id,
            payload={
                "proposal_id": str(proposal.id),
                "decision": eval_result.decision.value,
                "reason_codes": [rc.value for rc in eval_result.reason_codes],
                "trust_score": eval_result.trust_score,
                "risk_score": eval_result.risk_score,
            },
        )

        # 8. Action routing and budget reservation
        next_action: str
        if eval_result.decision == PolicyDecision.APPROVE:
            proposal.state = ProposalState.APPROVED
            next_action = "CREATE_CHECKOUT"
            # Atomically reserve budget
            await self.ledger_service.reserve_budget(
                policy_id=policy.id,
                proposal_id=proposal.id,
                amount_paise=proposal.amount_paise,
                category=catalog_item.category,
                actor_type=ActorType.POLICY_ENGINE,
                correlation_id=corr_id,
            )

        elif eval_result.decision == PolicyDecision.REQUIRE_APPROVAL:
            proposal.state = ProposalState.PENDING_APPROVAL
            next_action = "REQUIRE_HUMAN_APPROVAL"
        else:  # DENY
            proposal.state = ProposalState.DENIED
            next_action = "NONE"

        agent_run.state = AgentRunState.COMPLETED
        await self.session.flush()

        return OrchestrationOutcome(
            run_id=agent_run.id,
            proposal_id=proposal.id,
            state=ProposalState(proposal.state),
            decision=eval_result.decision,
            reason_codes=eval_result.reason_codes,
            explanations=explain_decision(eval_result.decision, rule_trace_dicts),
            risk_score=eval_result.risk_score,
            trust_score=eval_result.trust_score,
            next_action=next_action,
            amount_paise=proposal.amount_paise,
            currency=proposal.currency,
            item_name=catalog_item.name,
            merchant_name=catalog_item.merchant_name,
            agent_rationale=intent.agent_rationale,
            rule_trace=rule_trace_dicts,
            category=catalog_item.category,
        )
