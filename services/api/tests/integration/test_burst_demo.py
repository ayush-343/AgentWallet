"""
Six purchases of ₹900 at the same moment, with ₹5,000 left for the day. Exactly five may pass.
"""

from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import get_settings
from app.db.migrate import run_migrations
from app.dependencies import get_db
from app.main import app
from seeds.seed_demo import async_seed_demo_data
from tests.helpers import assert_five_of_six_pass, budget, buy


@pytest.fixture
async def file_client(tmp_path: Path) -> AsyncGenerator[AsyncClient, None]:
    """The owner, on a database file. Requests get a connection each, as in the real app."""
    url = f"sqlite+aiosqlite:///{tmp_path}/burst.db"
    run_migrations(url)
    engine = create_async_engine(url, poolclass=NullPool, connect_args={"timeout": 60})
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


async def test_five_of_six_purchases_of_900_fit_in_5000(file_client: AsyncClient) -> None:
    await assert_five_of_six_pass(file_client)


async def test_the_limit_counts_from_what_was_already_spent_today(
    file_client: AsyncClient,
) -> None:
    paper = await buy(file_client, "Buy copier paper")
    assert paper["amount_paise"] == 80000
    await assert_five_of_six_pass(file_client)
    assert (await budget(file_client))["daily_spent_paise"] == 80000 + 5 * 90000
