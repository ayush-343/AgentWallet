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
)

from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import Settings
from app.db.base import Base
from app.dependencies import get_db
from app.main import app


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
async def client() -> AsyncGenerator[AsyncClient, None]:
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    test_sessionmaker = async_sessionmaker(test_engine, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with test_sessionmaker() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()
    await test_engine.dispose()
