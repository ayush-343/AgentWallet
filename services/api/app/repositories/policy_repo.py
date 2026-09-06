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

    async def get_by_id(self, entity_id: uuid.UUID) -> Policy | None:
        stmt = (
            select(Policy)
            .options(selectinload(Policy.envelopes))
            .where(Policy.id == entity_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_and_user(self, policy_id: uuid.UUID, user_id: uuid.UUID) -> Policy | None:
        stmt = (
            select(Policy)
            .options(selectinload(Policy.envelopes))
            .where(Policy.id == policy_id, Policy.user_id == user_id)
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

    async def lock_for_update(self, policy_id: uuid.UUID) -> Policy | None:
        """Lock the policy row for transactional budget evaluation."""
        stmt = (
            select(Policy)
            .options(selectinload(Policy.envelopes))
            .where(Policy.id == policy_id)
        )
        bind = self.session.bind
        dialect_name = getattr(getattr(bind, "dialect", None), "name", "")
        if dialect_name != "sqlite":
            stmt = stmt.with_for_update()
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

