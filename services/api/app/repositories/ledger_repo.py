"""
Repository for BudgetLedgerEntry calculations and mutations.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import date

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BudgetLedgerEntry, CategoryEnvelope, Policy
from app.domain import clock
from app.domain.enums import LedgerEntryStatus, LedgerKind
from app.policy_engine.models import LedgerSummarySnapshot
from app.repositories.base import BaseRepository

# Paying turns one reservation into two rows: the reservation, now CAPTURED, and the capture.
# Only one of them may count.
COUNTS_AS_SPENDING = or_(
    and_(
        BudgetLedgerEntry.kind == LedgerKind.RESERVE,
        BudgetLedgerEntry.status == LedgerEntryStatus.ACTIVE,
    ),
    and_(
        BudgetLedgerEntry.kind == LedgerKind.CAPTURE,
        BudgetLedgerEntry.status == LedgerEntryStatus.CAPTURED,
    ),
)


class LedgerRepository(BaseRepository[BudgetLedgerEntry]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(BudgetLedgerEntry, session)

    async def get_summary(
        self,
        user_id: uuid.UUID,
        envelopes: Iterable[CategoryEnvelope] = (),
        day: date | None = None,
    ) -> LedgerSummarySnapshot:
        """
        What this owner has spent, under every version of their policy.
        Category amounts cover the current period of each envelope.
        """
        day = day or clock.today()
        starts = {e.category_code: clock.period_start(e.recurring_period, day) for e in envelopes}
        rows = await self.session.execute(
            select(
                BudgetLedgerEntry.kind,
                BudgetLedgerEntry.category,
                BudgetLedgerEntry.effective_date,
                func.sum(BudgetLedgerEntry.amount_paise),
            )
            .join(Policy, Policy.id == BudgetLedgerEntry.policy_id)
            .where(Policy.user_id == user_id, COUNTS_AS_SPENDING)
            .group_by(
                BudgetLedgerEntry.kind,
                BudgetLedgerEntry.category,
                BudgetLedgerEntry.effective_date,
            )
        )

        totals: dict[str, int] = defaultdict(int)
        by_category: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        daily = 0
        for kind, category, spent_on, total in rows:
            amount = int(total)
            totals[kind] += amount
            if spent_on == day:
                daily += amount
            start = starts.get(category)
            if category and (start is None or spent_on >= start):
                by_category[kind][category] += amount

        return LedgerSummarySnapshot(
            total_reserved_paise=totals[LedgerKind.RESERVE],
            total_captured_paise=totals[LedgerKind.CAPTURE],
            daily_spent_paise=daily,
            category_spent_paise=dict(by_category[LedgerKind.CAPTURE]),
            category_reserved_paise=dict(by_category[LedgerKind.RESERVE]),
        )

    async def get_latest(
        self, proposal_id: uuid.UUID, kind: LedgerKind
    ) -> BudgetLedgerEntry | None:
        """The newest entry of this kind, read fresh from the database."""
        result = await self.session.execute(
            select(BudgetLedgerEntry)
            .where(BudgetLedgerEntry.proposal_id == proposal_id, BudgetLedgerEntry.kind == kind)
            .order_by(BudgetLedgerEntry.created_at.desc())
            .limit(1)
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def get_active_reservation(self, proposal_id: uuid.UUID) -> BudgetLedgerEntry | None:
        entry = await self.get_latest(proposal_id, LedgerKind.RESERVE)
        return entry if entry and entry.status == LedgerEntryStatus.ACTIVE else None
