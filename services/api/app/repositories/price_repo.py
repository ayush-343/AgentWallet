"""
Repository for the prices seen over time.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import median

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CatalogItem, PricePoint
from app.repositories.base import BaseRepository

HISTORY_DAYS = 90
# One or two sightings are not enough to call a price usual.
MIN_SIGHTINGS = 3


class PriceRepository(BaseRepository[PricePoint]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(PricePoint, session)

    async def usual_price(self, item_id: str, day: date) -> int | None:
        """Median price over the 90 days before `day`, or None if there is too little history."""
        seen = await self.session.scalars(
            select(PricePoint.amount_paise).where(
                PricePoint.catalog_item_id == item_id,
                PricePoint.observed_on >= day - timedelta(days=HISTORY_DAYS),
                PricePoint.observed_on < day,
            )
        )
        amounts = seen.all()
        return int(median(amounts)) if len(amounts) >= MIN_SIGHTINGS else None

    async def record(self, item: CatalogItem, day: date) -> None:
        """Remember today's price. Once a day, so repeated requests cannot shift the median."""
        seen = await self.session.scalar(
            select(PricePoint.id).where(
                PricePoint.catalog_item_id == item.id, PricePoint.observed_on == day
            )
        )
        if not seen:
            await self.create(
                PricePoint(catalog_item_id=item.id, observed_on=day, amount_paise=item.amount_paise)
            )
