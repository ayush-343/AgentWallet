"""
API routes for Agent Runs (/api/v1/agent).
"""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agent.orchestrator import AgentOrchestrator, FinishedRun, PurchaseRequest, RunExistsError
from app.agent.providers import get_model
from app.config import get_settings
from app.db.models import AgentRun
from app.dependencies import Caller, get_caller, get_db, get_owner
from app.domain.enums import AgentRunState, PolicyDecision, ProposalState
from app.repositories.agent_key_repo import AgentKeyRepository
from app.schemas.agent import (
    AgentRunDetail,
    AgentRunRequest,
    AgentRunResponse,
    AgentStepResponse,
    ModelOption,
    Suggestion,
)

router = APIRouter(prefix="/api/v1/agent", tags=["Agent"])
logger = logging.getLogger("agentwallet.agent")

NEXT_ACTION = {
    PolicyDecision.APPROVE: "CREATE_CHECKOUT",
    PolicyDecision.REQUIRE_APPROVAL: "REQUIRE_HUMAN_APPROVAL",
    PolicyDecision.DENY: "NONE",
}


@router.post("/runs", response_model=AgentRunResponse, status_code=status.HTTP_201_CREATED)
async def create_agent_run(
    run_in: AgentRunRequest,
    request: Request,
    caller: Caller = Depends(get_caller),
    db: AsyncSession = Depends(get_db),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
) -> AgentRunResponse:
    """Have an agent find an item and propose buying it. The policy decides."""
    # An agent always acts as itself. A person can choose which agent to run as.
    agent_key = caller.agent_key
    if agent_key and (run_in.provider or run_in.model):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "OWNER_ONLY",
                "message": "Only the owner can choose the model, because it may cost money.",
            },
        )
    if not agent_key and run_in.agent_key_id:
        agent_key = await AgentKeyRepository(db).get_by_id_and_user(
            run_in.agent_key_id, caller.user.id
        )
        if not agent_key or not agent_key.is_usable:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "AGENT_KEY_INACTIVE",
                    "message": "This agent's key is revoked or expired, so it cannot buy anything.",
                },
            )

    orchestrator = AgentOrchestrator(db, get_model(run_in.provider, run_in.model))
    try:
        finished = await orchestrator.execute_run(
            user=caller.user,
            policy_id=run_in.policy_id,
            request=PurchaseRequest(
                text=run_in.request,
                item_id=run_in.catalog_item_id,
                quantity=run_in.quantity,
                is_price_surge=run_in.is_price_surge,
            ),
            agent_key=agent_key,
            run_id=run_in.run_id,
            correlation_id=x_request_id or getattr(request.state, "request_id", None),
        )
    except RunExistsError as err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "RUN_EXISTS", "message": str(err)},
        ) from err
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "BAD_REQUEST", "message": str(err)},
        ) from err
    except Exception as err:
        logger.error("Agent orchestration failed: %s", err, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "ORCHESTRATION_ERROR",
                "message": "Agent run failed. Please try again.",
            },
        ) from err
    return _finished_response(finished, await _get_run(db, finished.run.id))


@router.get("/runs/{run_id}", response_model=AgentRunDetail)
async def get_agent_run(
    run_id: uuid.UUID,
    caller: Caller = Depends(get_caller),
    db: AsyncSession = Depends(get_db),
) -> AgentRunDetail:
    """A run and its steps so far. The owner sees every run, an agent only its own."""
    run = await _get_run(db, run_id)
    is_visible = run and run.user_id == caller.user.id
    if caller.agent_key:
        is_visible = is_visible and run and run.agent_key_id == caller.agent_key.id
    if not run or not is_visible:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "RUN_NOT_FOUND", "message": "This run does not exist."},
        )
    return AgentRunDetail(
        run_id=run.id,
        state=AgentRunState(run.state),
        request=run.input_text,
        provider=run.provider,
        model=run.model,
        answer=run.answer,
        suggestion=Suggestion.model_validate(run.suggestion) if run.suggestion else None,
        steps=_steps(run),
        proposal_id=run.proposals[0].id if run.proposals else None,
        created_at=run.created_at,
    )


@router.get("/models", response_model=list[ModelOption], dependencies=[Depends(get_owner)])
async def list_models() -> list[ModelOption]:
    """Who can read a request on this server, and whether each one is ready."""
    options = []
    for provider in ("ollama", "claude", "deterministic"):
        model = get_model(provider)
        note = await model.problem() if model else None
        options.append(
            ModelOption(
                provider=provider,
                model=model.model if model else None,
                is_default=provider == get_settings().LLM_PROVIDER,
                ready=note is None,
                note=note,
            )
        )
    return options


async def _get_run(db: AsyncSession, run_id: uuid.UUID) -> AgentRun | None:
    run: AgentRun | None = await db.scalar(
        select(AgentRun)
        .where(AgentRun.id == run_id)
        .options(selectinload(AgentRun.steps), selectinload(AgentRun.proposals))
        .execution_options(populate_existing=True)
    )
    return run


def _steps(run: AgentRun | None) -> list[AgentStepResponse]:
    return [AgentStepResponse.model_validate(step) for step in run.steps] if run else []


def _finished_response(finished: FinishedRun, saved: AgentRun | None) -> AgentRunResponse:
    run = finished.run
    response = AgentRunResponse(
        run_id=run.id,
        provider=run.provider,
        model=run.model,
        answer=run.answer,
        suggestion=Suggestion.model_validate(run.suggestion) if run.suggestion else None,
        steps=_steps(saved),
    )
    bought = finished.outcome.submitted
    if not bought:
        return response
    return response.model_copy(
        update={
            "proposal_id": bought.proposal.id,
            "state": ProposalState(bought.proposal.state),
            "decision": bought.decision,
            "reason_codes": bought.result.reason_codes,
            "explanations": bought.explanations,
            "risk_score": bought.result.risk_score,
            "trust_score": bought.result.trust_score,
            "next_action": NEXT_ACTION[bought.decision],
            "quantity": bought.quantity,
            "amount_paise": bought.amount_paise,
            "currency": bought.proposal.currency,
            "item_name": bought.item.name,
            "category": bought.item.category,
            "merchant_name": bought.item.merchant_name,
            "agent_rationale": bought.proposal.agent_rationale,
            "rule_trace": bought.rule_trace,
        }
    )
