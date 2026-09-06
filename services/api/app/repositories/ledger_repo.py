"""
Repository for BudgetLedgerEntry calculations and mutations.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BudgetLedgerEntry
from app.domain.enums import LedgerEntryStatus, LedgerKind
from app.repositories.base import BaseRepository


class LedgerSummary:
    def __init__(
        self,
        total_reserved_paise: int,
        total_captured_paise: int,
        daily_spent_paise: int,
        category_spent_paise: dict[str, int] | None = None,
        category_reserved_paise: dict[str, int] | None = None,
    ) -> None:
        self.total_reserved_paise = total_reserved_paise
        self.total_captured_paise = total_captured_paise
        self.daily_spent_paise = daily_spent_paise
        self.category_spent_paise = category_spent_paise or {}
        self.category_reserved_paise = category_reserved_paise or {}

    @property
    def total_committed_paise(self) -> int:
        return self.total_reserved_paise + self.total_captured_paise

    def get_category_committed_paise(self, category: str) -> int:
        return self.category_spent_paise.get(category, 0) + self.category_reserved_paise.get(
            category, 0
        )


class LedgerRepository(BaseRepository[BudgetLedgerEntry]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(BudgetLedgerEntry, session)

    async def get_summary_for_policy(
        self, policy_id: uuid.UUID, target_date: date | None = None
    ) -> LedgerSummary:
        if target_date is None:
            target_date = date.today()

        # Active reservations (RESERVE kind with ACTIVE status)
        reserved_stmt = select(func.coalesce(func.sum(BudgetLedgerEntry.amount_paise), 0)).where(
            BudgetLedgerEntry.policy_id == policy_id,
            BudgetLedgerEntry.kind == LedgerKind.RESERVE,
            BudgetLedgerEntry.status == LedgerEntryStatus.ACTIVE,
        )
        reserved_res = await self.session.execute(reserved_stmt)
        total_reserved = int(reserved_res.scalar_one())

        # Captured spend (CAPTURE kind with CAPTURED status)
        captured_stmt = select(func.coalesce(func.sum(BudgetLedgerEntry.amount_paise), 0)).where(
            BudgetLedgerEntry.policy_id == policy_id,
            BudgetLedgerEntry.kind == LedgerKind.CAPTURE,
            BudgetLedgerEntry.status == LedgerEntryStatus.CAPTURED,
        )
        captured_res = await self.session.execute(captured_stmt)
        total_captured = int(captured_res.scalar_one())

        # Daily spend (Captured today + Active reservations made today)
        daily_stmt = select(func.coalesce(func.sum(BudgetLedgerEntry.amount_paise), 0)).where(
            BudgetLedgerEntry.policy_id == policy_id,
            BudgetLedgerEntry.effective_date == target_date,
            BudgetLedgerEntry.status.in_([LedgerEntryStatus.ACTIVE, LedgerEntryStatus.CAPTURED]),
        )
        daily_res = await self.session.execute(daily_stmt)
        daily_spent = int(daily_res.scalar_one())

        # Category breakdown for active reservations
        cat_res_stmt = (
            select(
                BudgetLedgerEntry.category,
                func.coalesce(func.sum(BudgetLedgerEntry.amount_paise), 0),
            )
            .where(
                BudgetLedgerEntry.policy_id == policy_id,
                BudgetLedgerEntry.kind == LedgerKind.RESERVE,
                BudgetLedgerEntry.status == LedgerEntryStatus.ACTIVE,
                BudgetLedgerEntry.category.is_not(None),
            )
            .group_by(BudgetLedgerEntry.category)
        )
        cat_res_rows = await self.session.execute(cat_res_stmt)
        category_reserved_paise = {
            row[0]: int(row[1]) for row in cat_res_rows.all() if row[0] is not None
        }

        # Category breakdown for captured spend
        cat_cap_stmt = (
            select(
                BudgetLedgerEntry.category,
                func.coalesce(func.sum(BudgetLedgerEntry.amount_paise), 0),
            )
            .where(
                BudgetLedgerEntry.policy_id == policy_id,
                BudgetLedgerEntry.kind == LedgerKind.CAPTURE,
                BudgetLedgerEntry.status == LedgerEntryStatus.CAPTURED,
                BudgetLedgerEntry.category.is_not(None),
            )
            .group_by(BudgetLedgerEntry.category)
        )
        cat_cap_rows = await self.session.execute(cat_cap_stmt)
        category_spent_paise = {
            row[0]: int(row[1]) for row in cat_cap_rows.all() if row[0] is not None
        }

        return LedgerSummary(
            total_reserved_paise=total_reserved,
            total_captured_paise=total_captured,
            daily_spent_paise=daily_spent,
            category_spent_paise=category_spent_paise,
            category_reserved_paise=category_reserved_paise,
        )


    async def list_by_policy(self, policy_id: uuid.UUID) -> Sequence[BudgetLedgerEntry]:
        stmt = (
            select(BudgetLedgerEntry)
            .where(BudgetLedgerEntry.policy_id == policy_id)
            .order_by(BudgetLedgerEntry.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_active_reservation(self, proposal_id: uuid.UUID) -> BudgetLedgerEntry | None:
        stmt = select(BudgetLedgerEntry).where(
            BudgetLedgerEntry.proposal_id == proposal_id,
            BudgetLedgerEntry.kind == LedgerKind.RESERVE,
            BudgetLedgerEntry.status == LedgerEntryStatus.ACTIVE,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
