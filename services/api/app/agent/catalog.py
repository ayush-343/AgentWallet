"""
Catalog discovery adapter for querying verified merchant items.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CatalogItem
from app.repositories.catalog_repo import CatalogRepository


class MockCatalogAdapter:
    """Adapter for searching and retrieving catalog items."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = CatalogRepository(session)

    async def get_item(self, item_id: str) -> CatalogItem | None:
        return await self.repo.get_by_id(item_id)

    async def list_items(self, category: str | None = None) -> Sequence[CatalogItem]:
        if category:
            return await self.repo.get_by_category(category)
        return await self.repo.list_all()

    async def find_matching_item(
        self, preferred_id: str | None, category: str | None = None
    ) -> CatalogItem | None:
        """Find the best catalog item based on ID or category."""
        if preferred_id:
            item = await self.get_item(preferred_id)
            if item:
                return item

        if category:
            items = await self.list_items(category)
            if items:
                return items[0]

        return None

