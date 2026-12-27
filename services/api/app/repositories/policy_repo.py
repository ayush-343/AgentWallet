"""
Repository for Policy entities.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Policy
from app.domain.enums import PolicyStatus
from app.repositories.base import BaseRepository


class PolicyRepository(BaseRepository[Policy]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Policy, session)

    async def get_by_id(self, id_val: object) -> Policy | None:
        stmt = (
            select(Policy)
            .options(selectinload(Policy.envelopes))
            .where(Policy.id == id_val)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_and_user(self, policy_id: uuid.UUID, user_id: uuid.UUID) -> Policy | None:
        stmt = (
            select(Policy)
            .options(selectinload(Policy.envelopes))
            .where(Policy.id == policy_id, Policy.user_id == user_id)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_by_user(self, user_id: uuid.UUID) -> Policy | None:
        stmt = (
            select(Policy)
            .options(selectinload(Policy.envelopes))
            .where(Policy.user_id == user_id, Policy.status == PolicyStatus.ACTIVE)
            .order_by(Policy.version.desc())
            .limit(1)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_user(self, user_id: uuid.UUID) -> Sequence[Policy]:
        stmt = (
            select(Policy)
            .options(selectinload(Policy.envelopes))
            .where(Policy.user_id == user_id)
            .order_by(Policy.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
