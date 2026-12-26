"""
API routes for Agent Runs (/api/v1/agent/runs).
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.orchestrator import AgentOrchestrator
from app.agent.providers.base import BaseLLMProvider
from app.agent.providers.deterministic import DeterministicLLMProvider
from app.agent.providers.ollama import OllamaLLMProvider
from app.config import get_settings
from app.db.models import AgentApiKey, User
from app.dependencies import get_authenticated_agent_key, get_current_user, get_db
from app.repositories.agent_key_repo import AgentKeyRepository
from app.schemas.agent import AgentRunRequest, AgentRunResponse

router = APIRouter(prefix="/api/v1/agent", tags=["Agent"])
logger = logging.getLogger("agentwallet.agent")


@router.post("/runs", response_model=AgentRunResponse, status_code=status.HTTP_201_CREATED)
async def create_agent_run(
    run_in: AgentRunRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    agent_key_auth: AgentApiKey | None = Depends(get_authenticated_agent_key),
    db: AsyncSession = Depends(get_db),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
) -> AgentRunResponse:
    """Execute an agent procurement workflow against an active policy."""
    correlation_id = x_request_id or getattr(request.state, "request_id", None)
    settings = get_settings()

    # Determine active agent key (from auth header or explicit request payload)
    active_agent_key = agent_key_auth
    if not active_agent_key and run_in.agent_key_id:
        key_repo = AgentKeyRepository(db)
        active_agent_key = await key_repo.get_by_id_and_user(run_in.agent_key_id, current_user.id)

    # Determine LLM Provider (Deterministic by default, or Local Ollama)
    provider_name = (run_in.provider or settings.LLM_PROVIDER).lower()
    llm_provider: BaseLLMProvider
    if provider_name == "ollama":
        llm_provider = OllamaLLMProvider(
            base_url=settings.OLLAMA_BASE_URL,
            model=run_in.model or settings.OLLAMA_MODEL,
        )
    else:
        llm_provider = DeterministicLLMProvider()

    orchestrator = AgentOrchestrator(db, llm_provider=llm_provider)

    try:
        outcome = await orchestrator.execute_run(
            user=current_user,
            policy_id=run_in.policy_id,
            request_text=run_in.request,
            catalog_item_id=run_in.catalog_item_id,
            correlation_id=correlation_id,
            agent_key=active_agent_key,
            is_price_surge=run_in.is_price_surge,
        )
        await db.commit()
    except ValueError as err:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "BAD_REQUEST", "message": str(err)},
        ) from err
    except Exception as err:
        await db.rollback()
        logger.error("Agent orchestration failed: %s", err, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "ORCHESTRATION_ERROR",
                "message": "Agent run failed. Please try again.",
            },
        ) from err

    return AgentRunResponse(
        run_id=outcome.run_id,
        proposal_id=outcome.proposal_id,
        state=outcome.state,
        decision=outcome.decision,
        reason_codes=outcome.reason_codes,
        explanations=outcome.explanations,
        risk_score=outcome.risk_score,
        trust_score=outcome.trust_score,
        next_action=outcome.next_action,
        amount_paise=outcome.amount_paise,
        currency=outcome.currency,
        item_name=outcome.item_name,
        category=outcome.category,
        merchant_name=outcome.merchant_name,
        agent_rationale=outcome.agent_rationale,
        rule_trace=outcome.rule_trace,
    )
