"""
Repository for Proposal entities.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import CatalogItem, Proposal
from app.domain.enums import ProposalState
from app.repositories.base import BaseRepository


class ProposalRepository(BaseRepository[Proposal]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Proposal, session)

    async def count_paid(self, user_id: uuid.UUID, merchant_id: str) -> int:
        """How many times this owner has paid this merchant."""
        count = await self.session.scalar(
            select(func.count(Proposal.id))
            .join(CatalogItem, CatalogItem.id == Proposal.catalog_item_id)
            .where(
                Proposal.user_id == user_id,
                Proposal.state == ProposalState.PAID,
                CatalogItem.merchant_id == merchant_id,
            )
        )
        return count or 0

    async def get_with_details(
        self, proposal_id: uuid.UUID, user_id: uuid.UUID, agent_key_id: uuid.UUID | None = None
    ) -> Proposal | None:
        """One proposal in this wallet. With an agent key, only one that agent made."""
        stmt = (
            select(Proposal)
            .where(Proposal.id == proposal_id, Proposal.user_id == user_id)
            .options(
                selectinload(Proposal.evaluation),
                selectinload(Proposal.approval),
                selectinload(Proposal.payment_attempts),
                selectinload(Proposal.catalog_item),
            )
            .execution_options(populate_existing=True)
        )
        if agent_key_id:
            stmt = stmt.where(Proposal.agent_run.has(agent_key_id=agent_key_id))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_user(
        self,
        user_id: uuid.UUID,
        limit: int = 50,
        offset: int = 0,
        agent_key_id: uuid.UUID | None = None,
    ) -> Sequence[Proposal]:
        stmt = (
            select(Proposal)
            .where(Proposal.user_id == user_id)
            .options(
                selectinload(Proposal.evaluation),
                selectinload(Proposal.approval),
                selectinload(Proposal.payment_attempts),
            )
            .order_by(Proposal.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if agent_key_id:
            stmt = stmt.where(Proposal.agent_run.has(agent_key_id=agent_key_id))
        result = await self.session.execute(stmt)
        return result.scalars().all()
