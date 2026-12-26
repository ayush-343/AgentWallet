"""
Concurrent spending on PostgreSQL, where row locks behave differently from SQLite.

Runs only when TEST_POSTGRES_URL is set (CI sets it), in a database created for the test.
"""

import asyncio
import os
import uuid
from collections.abc import AsyncGenerator, Iterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.db.migrate import run_migrations
from app.dependencies import get_db
from app.main import app
from seeds.seed_demo import DEMO_POLICY_ID, async_seed_demo_data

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
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        await async_seed_demo_data(session)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
    await engine.dispose()


async def test_parallel_agents_neither_hang_nor_overspend(postgres_client: AsyncClient) -> None:
    """12 agents ask for ₹1,500 at once from a ₹6,000 envelope. Exactly 4 can have it."""

    async def buy() -> dict[str, str]:
        response = await postgres_client.post(
            "/api/v1/agent/runs",
            json={"policy_id": str(DEMO_POLICY_ID), "request": "Purchase AWS EC2 compute credits"},
        )
        assert response.status_code == 201, response.text
        result: dict[str, str] = response.json()
        return result

    async with asyncio.timeout(20):
        results = await asyncio.gather(*(buy() for _ in range(12)))

    states = [result["state"] for result in results]
    assert states.count("APPROVED") == 4
    assert states.count("DENIED") == 8

    budget = (await postgres_client.get(f"/api/v1/policies/{DEMO_POLICY_ID}/budget")).json()
    cloud = next(e for e in budget["envelopes"] if e["category_code"] == "cloud_compute")
    assert cloud["committed_paise"] == cloud["allocated_paise"] == 600000
