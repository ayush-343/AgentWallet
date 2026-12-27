"""
Runs an agent for one request, and keeps a record of every step it takes.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.loop import Outcome, Step, buy_chosen, run_model, run_offline
from app.agent.providers.base import ChatModel, ModelError
from app.agent.purchasing import Checked, Purchasing
from app.audit.service import AuditService
from app.db.models import AgentApiKey, AgentRun, AgentStep, CatalogItem, Policy, User
from app.domain.enums import ActorType, AgentRunState, AggregateType
from app.repositories.policy_repo import PolicyRepository


class RunExistsError(Exception):
    """The caller picked an id that another run already has."""


@dataclass(frozen=True)
class PurchaseRequest:
    text: str
    # Set when the caller already knows what it wants, so that no model has to choose
    item_id: str | None = None
    quantity: int | None = None
    is_price_surge: bool = False


@dataclass(frozen=True)
class FinishedRun:
    run: AgentRun
    outcome: Outcome


class AgentOrchestrator:
    def __init__(self, session: AsyncSession, model: ChatModel | None = None) -> None:
        self.session = session
        self.model = model
        self.audit = AuditService(session)

    async def execute_run(
        self,
        user: User,
        policy_id: uuid.UUID,
        request: PurchaseRequest,
        agent_key: AgentApiKey | None = None,
        run_id: uuid.UUID | None = None,
        correlation_id: str | None = None,
    ) -> FinishedRun:
        policy = await PolicyRepository(self.session).get_by_id_and_user(policy_id, user.id)
        if not policy:
            raise ValueError(f"Policy {policy_id} not found or not owned by user.")
        if run_id and (await self.session.get(AgentRun, run_id)) is not None:
            raise RunExistsError(f"Run {run_id} already exists.")

        run = AgentRun(
            id=run_id or uuid.uuid4(),
            user_id=user.id,
            policy_id=policy.id,
            agent_key_id=agent_key.id if agent_key else None,
            input_text=request.text,
            provider="deterministic",
            state=AgentRunState.CREATED,
            correlation_id=correlation_id or f"corr-{uuid.uuid4()}",
        )
        if request.item_id:
            run.provider = "caller"
        elif self.model:
            run.provider, run.model = self.model.provider, self.model.model
        self.session.add(run)
        await self.session.flush()
        await self._log(
            run,
            "RUN_CREATED",
            ActorType.AGENT,
            {"request": request.text, "policy_id": str(policy.id)},
        )
        # Saved before the model is asked. That can take seconds, and the wallet must not stay
        # locked meanwhile. It also means a run that fails is still on record.
        await self.session.commit()
        # Kept apart from the run, which cannot be read any more once a rollback expires it
        saved_id = run.id

        try:
            outcome = await self._run(user, policy, run, request, agent_key)
            run.state = AgentRunState.COMPLETED
            run.answer = outcome.answer or None
            run.suggestion = describe_suggestion(outcome.suggestion)
            if not outcome.submitted:
                await self._log(
                    run, "NOTHING_PROPOSED", ActorType.AGENT, {"answer": outcome.answer}
                )
            await self.session.commit()
            return FinishedRun(run, outcome)
        except Exception as err:
            await self.session.rollback()
            await self._mark_failed(saved_id, err)
            raise

    async def _run(
        self,
        user: User,
        policy: Policy,
        run: AgentRun,
        request: PurchaseRequest,
        agent_key: AgentApiKey | None,
    ) -> Outcome:
        purchasing = Purchasing(self.session, user, policy, run, agent_key, request.is_price_surge)
        position = 0

        async def record(step: Step) -> None:
            """Saved at once, so that a run can be followed while it works."""
            nonlocal position
            position += 1
            self.session.add(AgentStep(run_id=run.id, position=position, **asdict(step)))
            await self.session.commit()

        if request.item_id:
            item = await self.session.get(CatalogItem, request.item_id)
            if not item:
                raise ValueError(f"The catalog has no item '{request.item_id}'.")
            quantity = request.quantity or 1
            return await buy_chosen(item, request.text, quantity, purchasing, record)
        if self.model:
            try:
                return await run_model(self.model, request.text, purchasing, record)
            except ModelError as err:
                run.provider, run.model = "deterministic", None
                await record(Step("fallback", self.model.provider, {}, {"reason": str(err)}))
        return await run_offline(request.text, purchasing, record)

    async def _mark_failed(self, run_id: uuid.UUID, err: Exception) -> None:
        run = await self.session.get_one(AgentRun, run_id)
        run.state = AgentRunState.FAILED
        reason = str(err) if isinstance(err, ValueError) else type(err).__name__
        await self._log(run, "RUN_FAILED", ActorType.SYSTEM, {"error": reason})
        await self.session.commit()

    async def _log(
        self, run: AgentRun, event: str, actor: ActorType, payload: dict[str, str]
    ) -> None:
        await self.audit.log_event(
            user_id=run.user_id,
            aggregate_type=AggregateType.AGENT_RUN,
            aggregate_id=str(run.id),
            event_type=event,
            actor_type=actor,
            actor_id=str(run.user_id) if actor == ActorType.AGENT else None,
            correlation_id=run.correlation_id,
            payload=payload,
        )


def describe_suggestion(checked: Checked | None) -> dict[str, object] | None:
    if not checked:
        return None
    return {
        "item_id": checked.item.id,
        "item_name": checked.item.name,
        "quantity": checked.quantity,
        "amount_paise": checked.amount_paise,
        "decision": checked.decision.value,
    }
