"""
Repository for CatalogItem entities.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CatalogItem
from app.repositories.base import BaseRepository


class CatalogRepository(BaseRepository[CatalogItem]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(CatalogItem, session)

    async def list_all(self) -> Sequence[CatalogItem]:
        stmt = select(CatalogItem).order_by(CatalogItem.amount_paise.asc())
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_by_category(self, category: str) -> Sequence[CatalogItem]:
        stmt = select(CatalogItem).where(CatalogItem.category == category)
        result = await self.session.execute(stmt)
        return result.scalars().all()
