"""
Repository for Proposal and PolicyEvaluation entities.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import PolicyEvaluation, Proposal
from app.repositories.base import BaseRepository


class ProposalRepository(BaseRepository[Proposal]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Proposal, session)

    async def get_with_details(self, proposal_id: uuid.UUID, user_id: uuid.UUID) -> Proposal | None:
        stmt = (
            select(Proposal)
            .where(Proposal.id == proposal_id, Proposal.user_id == user_id)
            .options(
                selectinload(Proposal.evaluation),
                selectinload(Proposal.approval),
                selectinload(Proposal.payment_attempts),
                selectinload(Proposal.catalog_item),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_user(
        self, user_id: uuid.UUID, limit: int = 50, offset: int = 0
    ) -> Sequence[Proposal]:
        stmt = (
            select(Proposal)
            .where(Proposal.user_id == user_id)
            .options(
                selectinload(Proposal.evaluation),
                selectinload(Proposal.approval),
            )
            .order_by(Proposal.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_by_policy(self, policy_id: uuid.UUID) -> Sequence[Proposal]:
        stmt = (
            select(Proposal)
            .where(Proposal.policy_id == policy_id)
            .order_by(Proposal.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def lock_for_update(self, proposal_id: uuid.UUID) -> Proposal | None:
        stmt = (
            select(Proposal)
            .where(Proposal.id == proposal_id)
            .options(
                selectinload(Proposal.evaluation),
                selectinload(Proposal.approval),
                selectinload(Proposal.payment_attempts),
            )
            .with_for_update()
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def save_evaluation(self, evaluation: PolicyEvaluation) -> PolicyEvaluation:
        self.session.add(evaluation)
        await self.session.flush()
        return evaluation
