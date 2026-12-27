"""
Demo Reset API endpoint (/api/v1/demo/reset) for hackathon evaluation and demo replays.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import (
    AgentApiKey,
    AgentRun,
    AgentStep,
    Approval,
    AuditEvent,
    BudgetLedgerEntry,
    CatalogItem,
    CategoryEnvelope,
    PaymentAttempt,
    Policy,
    PolicyEvaluation,
    PricePoint,
    Proposal,
    User,
    WebhookEvent,
)
from app.dependencies import get_db, get_owner
from seeds.seed_demo import async_seed_demo_data

logger = logging.getLogger("demo_reset")
router = APIRouter(prefix="/api/v1/demo", tags=["Demo"], dependencies=[Depends(get_owner)])


@router.post("/reset", status_code=status.HTTP_200_OK)
async def reset_demo_state(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Delete every record and load the demo wallet again. Only a person, only in demo mode."""
    if not get_settings().DEMO_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "DEMO_MODE_OFF",
                "message": "Reset deletes every record, so it only works in demo mode.",
            },
        )
    for model in (
        WebhookEvent,
        PaymentAttempt,
        Approval,
        BudgetLedgerEntry,
        PolicyEvaluation,
        Proposal,
        AgentStep,
        AgentRun,
        AuditEvent,
        AgentApiKey,
        CategoryEnvelope,
        Policy,
        PricePoint,
        CatalogItem,
        User,
    ):
        await db.execute(delete(model))
    seed_result = await async_seed_demo_data(db)
    logger.info("Demo wallet restored: %s", seed_result)
    return {
        "status": "RESET_SUCCESSFUL",
        "message": "Demo data restored. Every balance is back to its starting value.",
        "data": seed_result,
    }
