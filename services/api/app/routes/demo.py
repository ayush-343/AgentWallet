"""
Demo Reset API endpoint (/api/v1/demo/reset) for hackathon evaluation and demo replays.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AgentApiKey,
    AgentRun,
    Approval,
    AuditEvent,
    BudgetLedgerEntry,
    CatalogItem,
    CategoryEnvelope,
    PaymentAttempt,
    Policy,
    PolicyEvaluation,
    Proposal,
    User,
    WebhookEvent,
)
from app.dependencies import get_db
from seeds.seed_demo import async_seed_demo_data

logger = logging.getLogger("demo_reset")
router = APIRouter(prefix="/api/v1/demo", tags=["Demo"])


@router.post("/reset", status_code=status.HTTP_200_OK)
async def reset_demo_state(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """
    Wipe historical demo runs, proposals, approvals, payment attempts, and ledger entries,
    and cleanly restore the initial active demo policy, envelopes, agent keys, and budget.
    """
    try:
        # Delete dependent transaction records
        await db.execute(delete(WebhookEvent))
        await db.execute(delete(PaymentAttempt))
        await db.execute(delete(Approval))
        await db.execute(delete(BudgetLedgerEntry))
        await db.execute(delete(PolicyEvaluation))
        await db.execute(delete(Proposal))
        await db.execute(delete(AgentRun))
        await db.execute(delete(AuditEvent))
        await db.execute(delete(AgentApiKey))
        await db.execute(delete(CategoryEnvelope))
        await db.execute(delete(Policy))
        await db.execute(delete(CatalogItem))
        await db.execute(delete(User))
        await db.flush()


        # Re-seed fresh demo state
        seed_result = await async_seed_demo_data(db)
        logger.info("Demo database state reset successfully: %s", seed_result)

        return {
            "status": "RESET_SUCCESSFUL",
            "message": "Demo database restored to initial clean state with full ₹5,000 budget.",
            "data": seed_result,
        }
    except Exception as err:
        await db.rollback()
        logger.error("Failed to reset demo state: %s", err)
        return {
            "status": "ERROR",
            "message": f"Failed to reset demo database: {err}",
        }
