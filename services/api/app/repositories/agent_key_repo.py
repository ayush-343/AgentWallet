"""
Repository for AgentApiKey entity.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AgentApiKey
from app.repositories.base import BaseRepository


def hash_api_key(raw_key: str) -> str:
    """Deterministic SHA-256 hash for secure API key lookup."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


class AgentKeyRepository(BaseRepository[AgentApiKey]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(AgentApiKey, session)

    async def get_by_hash(self, key_hash: str) -> AgentApiKey | None:
        stmt = select(AgentApiKey).where(
            AgentApiKey.key_hash == key_hash, AgentApiKey.is_active.is_(True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_raw_key(self, raw_key: str) -> AgentApiKey | None:
        return await self.get_by_hash(hash_api_key(raw_key))

    async def list_by_user(self, user_id: uuid.UUID) -> Sequence[AgentApiKey]:
        stmt = (
            select(AgentApiKey)
            .where(AgentApiKey.user_id == user_id)
            .order_by(AgentApiKey.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_by_id_and_user(
        self, key_id: uuid.UUID, user_id: uuid.UUID
    ) -> AgentApiKey | None:
        stmt = select(AgentApiKey).where(
            AgentApiKey.id == key_id, AgentApiKey.user_id == user_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
