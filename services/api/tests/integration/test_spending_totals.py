"""
Balances stay right when money is paid, the day or month changes, or the policy is edited.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from httpx import AsyncClient

from app.domain import clock
from tests.helpers import budget, buy, edit_policy, pay

pytestmark = pytest.mark.usefixtures("seeded")

PAPER = 80000
CHAIR = 450000


def set_today(monkeypatch: pytest.MonkeyPatch, day: str) -> None:
    monkeypatch.setattr(clock, "today", lambda: date.fromisoformat(day))


async def test_paying_does_not_count_the_purchase_twice(client: AsyncClient) -> None:
    paper = await buy(client, "Buy copier paper")
    assert (await budget(client))["daily_spent_paise"] == PAPER

    await pay(client, paper["proposal_id"])

    after = await budget(client)
    assert after["daily_spent_paise"] == PAPER
    assert after["total_captured_paise"] == PAPER
    assert after["total_reserved_paise"] == 0


async def test_editing_the_policy_does_not_erase_spending(client: AsyncClient) -> None:
    await pay(client, (await buy(client, "Buy copier paper"))["proposal_id"])
    await buy(client, "Buy EC2 compute")
    before = await budget(client)

    await edit_policy(client, name="Same limits, new version")

    after = await budget(client)
    assert after["policy_id"] != before["policy_id"]
    for total in ("total_captured_paise", "total_reserved_paise", "daily_spent_paise"):
        assert after[total] == before[total] > 0
    assert after["envelopes"]["office_supplies"]["spent_paise"] == PAPER
    assert after["envelopes"]["cloud_compute"]["reserved_paise"] == 150000


async def test_approving_an_old_request_uses_the_current_limits(client: AsyncClient) -> None:
    """The owner tightens the budget while a request waits. The old, larger one is gone."""
    chair = await buy(client, "Order an ergonomic chair")
    await edit_policy(client, total_limit_paise=300000, envelopes=[])

    response = await client.post(f"/api/v1/proposals/{chair['proposal_id']}/approve", json={})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INSUFFICIENT_BUDGET"
    assert "₹3,000.00" in response.json()["error"]["message"]


async def test_a_monthly_envelope_refills_but_the_total_does_not(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_today(monkeypatch, "2026-01-31")
    await pay(client, (await buy(client, "Buy copier paper"))["proposal_id"])
    january = await budget(client)
    assert january["envelopes"]["office_supplies"]["available_paise"] == 1000000 - PAPER

    set_today(monkeypatch, "2026-02-01")
    february = await budget(client)
    assert february["envelopes"]["office_supplies"]["available_paise"] == 1000000
    assert february["daily_spent_paise"] == 0
    assert february["available_budget_paise"] == 2000000 - PAPER


async def test_money_reserved_yesterday_and_paid_today_counts_yesterday(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It passed yesterday's limit. Counting it again today would use up today's."""
    set_today(monkeypatch, "2026-03-10")
    paper = await buy(client, "Buy copier paper")
    set_today(monkeypatch, "2026-03-11")
    await pay(client, paper["proposal_id"])
    assert (await budget(client))["daily_spent_paise"] == 0
    set_today(monkeypatch, "2026-03-10")
    assert (await budget(client))["daily_spent_paise"] == PAPER


@pytest.mark.parametrize(
    ("period", "start"),
    [
        ("DAILY", "2026-03-12"),
        ("WEEKLY", "2026-03-09"),  # 12 March 2026 is a Thursday, so the week began on the 9th
        ("MONTHLY", "2026-03-01"),
        ("NONE", None),
    ],
)
def test_when_each_envelope_period_starts(period: str, start: str | None) -> None:
    expected = date.fromisoformat(start) if start else None
    assert clock.period_start(period, date(2026, 3, 12)) == expected


def test_the_budget_day_follows_indian_time() -> None:
    """20:00 UTC is already 01:30 the next day in India."""
    assert clock.today(datetime(2026, 1, 31, 20, 0, tzinfo=UTC)) == date(2026, 2, 1)
    assert clock.today(datetime(2026, 1, 31, 18, 0, tzinfo=UTC)) == date(2026, 1, 31)


async def test_an_envelope_typed_in_capitals_is_still_enforced(client: AsyncClient) -> None:
    """Spending is recorded under office_supplies. 'Office_Supplies' used to never fill up."""
    policy = (await client.get("/api/v1/policies/active")).json()
    office = next(e for e in policy["envelopes"] if e["category_code"] == "office_supplies")
    office |= {"category_code": " Office_Supplies ", "allocated_paise": 100000}
    await edit_policy(client, envelopes=[office])

    assert (await buy(client, "Buy copier paper"))["decision"] == "APPROVE"
    second = await buy(client, "Buy copier paper")
    assert second["decision"] == "DENY"
    assert "EXCEEDS_CATEGORY_ENVELOPE" in second["reason_codes"]


async def test_times_are_sent_with_their_timezone(client: AsyncClient) -> None:
    """Without it the browser reads UTC as local time and shows the wrong hour."""
    await buy(client, "Buy copier paper")
    created = (await client.get("/api/v1/proposals")).json()[0]["created_at"]
    assert datetime.fromisoformat(created).tzinfo is not None
