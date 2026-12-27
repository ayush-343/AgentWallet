"""
Trust and price checks use what really happened: payments made and prices seen.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import PricePoint
from app.domain import clock
from app.repositories.price_repo import PriceRepository
from tests.helpers import buy, edit_policy, pay

pytestmark = pytest.mark.usefixtures("seeded")

EC2 = "aws-compute-credit"


async def set_history(
    sessions: async_sessionmaker[AsyncSession], prices: dict[date, int], item: str = EC2
) -> None:
    async with sessions() as session:
        await session.execute(delete(PricePoint).where(PricePoint.catalog_item_id == item))
        session.add_all(
            PricePoint(catalog_item_id=item, observed_on=day, amount_paise=amount)
            for day, amount in prices.items()
        )
        await session.commit()


async def test_trust_grows_only_after_a_payment(client: AsyncClient) -> None:
    first = await buy(client, "Buy copier paper")
    assert first["trust_score"] == 90
    unpaid = await buy(client, "Buy copier paper")
    assert unpaid["trust_score"] == 90
    await pay(client, first["proposal_id"])
    assert (await buy(client, "Buy copier paper"))["trust_score"] == 100


async def test_paying_one_merchant_does_not_vouch_for_another(client: AsyncClient) -> None:
    await pay(client, (await buy(client, "Buy copier paper"))["proposal_id"])
    assert (await buy(client, "Buy EC2 compute"))["trust_score"] == 90


async def test_a_new_merchant_needs_a_human_until_it_has_been_paid(client: AsyncClient) -> None:
    await edit_policy(client, allowed_merchant_ids=[], min_trust_score_auto_approve=0)
    first = await buy(client, "Buy copier paper")
    assert first["reason_codes"] == ["NEW_MERCHANT_REVIEW"]
    await client.post(f"/api/v1/proposals/{first['proposal_id']}/approve", json={})
    await pay(client, first["proposal_id"])
    assert (await buy(client, "Buy copier paper"))["decision"] == "APPROVE"


async def test_the_demo_gpu_offer_is_caught_as_a_surge(client: AsyncClient) -> None:
    """Nobody says it is a surge. The price history does."""
    run = await buy(client, "Reserve burst GPU capacity for tonight's training job")
    assert run["amount_paise"] == 180000
    assert run["decision"] == "REQUIRE_APPROVAL"
    assert run["reason_codes"] == ["SURGE_SPIKE_REVIEW", "LOW_TRUST_REVIEW"]
    assert run["explanations"] == [
        "Needs human approval: ₹1,800.00 is 44% above the usual ₹1,250.00 (90-day median).",
        "Needs human approval: trust score of 70/100 is below required 75/100 "
        "(First purchase from this approved merchant; Price is over 20% above usual).",
    ]


async def test_every_other_demo_item_is_at_its_usual_price(client: AsyncClient) -> None:
    for item in (await client.get("/api/v1/catalog")).json():
        run = await buy(client, "Buy this", catalog_item_id=item["id"])
        is_surge = "SURGE_SPIKE_REVIEW" in {r["reason_code"] for r in run["rule_trace"]}
        assert is_surge == (item["id"] == "aws-gpu-burst"), item["id"]


async def test_the_usual_price_is_the_median_of_the_last_90_days(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    today = clock.today()
    await set_history(
        sessions,
        {
            today: 999999,  # today's price is what is being judged
            today - timedelta(days=1): 100000,
            today - timedelta(days=30): 500000,  # one odd day does not move a median
            today - timedelta(days=90): 110000,
            today - timedelta(days=91): 1,
        },
    )
    async with sessions() as session:
        assert await PriceRepository(session).usual_price(EC2, today) == 110000


async def test_too_little_history_is_not_a_usual_price(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    today = clock.today()
    await set_history(sessions, {today - timedelta(days=n): 100000 for n in (1, 2)})
    async with sessions() as session:
        assert await PriceRepository(session).usual_price(EC2, today) is None


async def test_each_run_records_the_price_it_saw_once_a_day(
    client: AsyncClient, sessions: async_sessionmaker[AsyncSession]
) -> None:
    await buy(client, "Buy EC2 compute")
    await buy(client, "Buy EC2 compute")
    async with sessions() as session:
        seen = await session.scalars(
            select(PricePoint.amount_paise).where(
                PricePoint.catalog_item_id == EC2, PricePoint.observed_on == clock.today()
            )
        )
        assert seen.all() == [150000]
