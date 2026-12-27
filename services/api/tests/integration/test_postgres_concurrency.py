"""
Concurrent spending on PostgreSQL, where row locks behave differently from SQLite.

Runs only when TEST_POSTGRES_URL is set (CI sets it), in a database created for the test.
"""

import asyncio
import os
import uuid
from collections.abc import AsyncGenerator, Iterator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.agent.providers.base import Reply
from app.config import get_settings
from app.db.migrate import run_migrations
from app.dependencies import get_db
from app.main import app
from seeds.seed_demo import async_seed_demo_data
from tests.helpers import (
    ScriptedModel,
    assert_five_of_six_pass,
    budget,
    buy,
    checkout,
    confirm,
    proposal,
    webhook,
)

POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")

pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="TEST_POSTGRES_URL is not set")


@pytest.fixture
def database_url() -> Iterator[str]:
    server = make_url(POSTGRES_URL or "")
    name = f"agentwallet_test_{uuid.uuid4().hex[:12]}"
    admin = create_engine(server, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    yield server.set(database=name).render_as_string(hide_password=False)
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))


@pytest.fixture
async def postgres_client(database_url: str) -> AsyncGenerator[AsyncClient, None]:
    run_migrations(database_url)
    engine = create_async_engine(database_url, pool_size=15)
    sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    async with sessions() as session:
        await async_seed_demo_data(session)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post("/api/v1/auth/login", json={"password": get_settings().OWNER_PASSWORD})
        yield client
    app.dependency_overrides.clear()
    await engine.dispose()


async def test_parallel_agents_neither_hang_nor_overspend(postgres_client: AsyncClient) -> None:
    """12 agents ask for ₹1,500 at once from a ₹6,000 envelope. Exactly 4 can have it."""

    async with asyncio.timeout(20):
        results = await asyncio.gather(
            *(buy(postgres_client, "Purchase AWS EC2 compute credits") for _ in range(12))
        )

    states = [result["state"] for result in results]
    assert states.count("APPROVED") == 4
    assert states.count("DENIED") == 8

    cloud = (await budget(postgres_client))["envelopes"]["cloud_compute"]
    assert cloud["committed_paise"] == cloud["allocated_paise"] == 600000
    await assert_chain_is_whole(postgres_client)


async def test_five_of_six_purchases_of_900_fit_in_5000(postgres_client: AsyncClient) -> None:
    async with asyncio.timeout(20):
        await assert_five_of_six_pass(postgres_client)


async def assert_chain_is_whole(client: AsyncClient) -> None:
    result = (await client.get("/api/v1/audit/verify")).json()
    assert result["valid"], result["problem"]
    assert result["count"] > 0


async def test_browser_and_webhook_at_the_same_moment_spend_once(
    postgres_client: AsyncClient,
) -> None:
    paper = (await buy(postgres_client, "Buy copier paper"))["proposal_id"]
    order = await checkout(postgres_client, paper)

    async with asyncio.timeout(20):
        *_, first, second = await asyncio.gather(
            confirm(postgres_client, paper, order),
            confirm(postgres_client, paper, order),
            webhook(postgres_client, "payment.captured", order, "evt_1"),
            webhook(postgres_client, "payment.captured", order, "evt_2", id="pay_from_webhook_2"),
        )

    assert (first.status_code, second.status_code) == (200, 200)
    assert (await proposal(postgres_client, paper))["state"] == "PAID"
    assert (await budget(postgres_client))["total_captured_paise"] == 80000
    await assert_chain_is_whole(postgres_client)


async def test_two_checkouts_at_the_same_moment_share_one_order(
    postgres_client: AsyncClient,
) -> None:
    """Two orders for one purchase could both be paid."""
    paper = (await buy(postgres_client, "Buy copier paper"))["proposal_id"]
    async with asyncio.timeout(20):
        orders = await asyncio.gather(*(checkout(postgres_client, paper) for _ in range(5)))
    assert len({order["order_id"] for order in orders}) == 1


async def test_two_decisions_at_the_same_moment_leave_one(postgres_client: AsyncClient) -> None:
    chair = (await buy(postgres_client, "Buy an ergonomic chair"))["proposal_id"]
    path = f"/api/v1/proposals/{chair}"

    async with asyncio.timeout(20):
        responses = await asyncio.gather(
            *(postgres_client.post(f"{path}/approve", json={}) for _ in range(3)),
            *(postgres_client.post(f"{path}/reject", json={}) for _ in range(3)),
        )

    assert sorted(r.status_code for r in responses) == [200, 409, 409, 409, 409, 409]
    state = (await proposal(postgres_client, chair))["state"]
    reserved = (await budget(postgres_client))["total_reserved_paise"]
    assert (state, reserved) in [("APPROVED", 450000), ("REJECTED", 0)]
    await assert_chain_is_whole(postgres_client)


async def test_a_slow_model_does_not_block_other_purchases(
    postgres_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The wallet must not stay locked while a model thinks."""
    thinking, answer = asyncio.Event(), asyncio.Event()

    class SlowModel(ScriptedModel):
        async def extract(self, *args: Any) -> Reply:
            thinking.set()
            await answer.wait()
            return await super().extract(*args)

    model = SlowModel(
        {"what": "ergonomic chair"},
        ("search_catalog", {"query": "ergonomic chair"}),
        ("propose_purchase", {"item_id": "chair-ergonomic", "reason": "It is ergonomic."}),
    )
    monkeypatch.setattr(
        "app.routes.agent.get_model", lambda provider, _: model if provider == "ollama" else None
    )
    async with asyncio.timeout(20):
        slow = asyncio.create_task(buy(postgres_client, "Buy a chair", provider="ollama"))
        await thinking.wait()
        assert (await buy(postgres_client, "Buy copier paper"))["state"] == "APPROVED"
        answer.set()
        assert (await slow)["state"] == "PENDING_APPROVAL"
    await assert_chain_is_whole(postgres_client)
