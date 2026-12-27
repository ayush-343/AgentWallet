"""
Pytest configuration and test fixtures.
"""

import os
import tempfile

# Pinned before the app is imported, so tests ignore any local .env, never reach a
# real database, and never call Razorpay.
os.environ.update(
    APP_ENV="test",
    DATABASE_URL=f"sqlite+aiosqlite:///{tempfile.mkdtemp(prefix='agentwallet-tests-')}/app.db",
    RAZORPAY_KEY_ID="rzp_test_mock_12345",
    NEXT_PUBLIC_RAZORPAY_KEY_ID="rzp_test_mock_12345",
    RAZORPAY_KEY_SECRET="mock_secret_12345",
    RAZORPAY_WEBHOOK_SECRET="mock_webhook_secret_12345",
    LLM_PROVIDER="deterministic",
    OWNER_PASSWORD="test-owner-password",
    DEMO_MODE="true",
)

from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import Settings, get_settings
from app.db.base import Base
from app.dependencies import get_db
from app.main import app
from seeds.seed_demo import async_seed_demo_data


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        APP_SECRET_KEY="test-secret-key-12345",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        RAZORPAY_KEY_ID="rzp_test_mock_12345",
        NEXT_PUBLIC_RAZORPAY_KEY_ID="rzp_test_mock_12345",
        RAZORPAY_KEY_SECRET="mock_secret_12345",
        RAZORPAY_WEBHOOK_SECRET="mock_webhook_secret_12345",
        FEATURE_RAZORPAY_ENABLED=True,
        LLM_PROVIDER="deterministic",
    )


@pytest_asyncio.fixture
async def sessions() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """An empty in-memory database that the app uses for the length of one test."""
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(test_engine, expire_on_commit=False, autoflush=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield factory
    app.dependency_overrides.clear()
    await test_engine.dispose()


@pytest_asyncio.fixture
async def anonymous(
    sessions: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncClient, None]:
    """A caller with no session. Tests add agent keys to it."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ac:
        yield ac


@pytest_asyncio.fixture
async def client(
    sessions: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncClient, None]:
    """The owner, signed in to the dashboard."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ac:
        signed_in = await ac.post(
            "/api/v1/auth/login", json={"password": get_settings().OWNER_PASSWORD}
        )
        assert signed_in.status_code == 200, signed_in.text
        yield ac


@pytest_asyncio.fixture
async def seeded(sessions: async_sessionmaker[AsyncSession]) -> None:
    """The demo policy, agent keys and catalog."""
    async with sessions() as session:
        await async_seed_demo_data(session)
