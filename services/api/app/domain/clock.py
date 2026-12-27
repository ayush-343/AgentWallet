"""
Which day it is for the budget. Call it as `clock.today()`, so tests can move the date.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.domain.enums import RecurringPeriod


def today(now: datetime | None = None) -> date:
    """The current day where the budget is managed, not where the server runs."""
    return (now or datetime.now(UTC)).astimezone(ZoneInfo(get_settings().BUDGET_TIMEZONE)).date()


def period_start(period: str, day: date) -> date | None:
    """First day of the envelope period containing `day`. None if the envelope never refills."""
    match period:
        case RecurringPeriod.DAILY:
            return day
        case RecurringPeriod.WEEKLY:
            return day - timedelta(days=day.weekday())
        case RecurringPeriod.MONTHLY:
            return day.replace(day=1)
        case _:
            return None
