"""
Startup safety: one source of truth for the schema, and no running on a broken database.
"""

import logging
from pathlib import Path
from typing import Any

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import Session

import app.main as main_module
from app.config import ENV_FILES
from app.db.base import Base
from app.db.migrate import run_migrations
from app.db.models import AgentApiKey, CatalogItem, CategoryEnvelope, Policy, User
from seeds.seed_demo import async_seed_demo_data, seed_demo_data


def test_migrations_match_the_models(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path}/schema.db"
    run_migrations(url)
    with create_engine(url).connect() as connection:
        drift = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert drift == []


def test_migrating_leaves_the_app_logging_alone(tmp_path: Path) -> None:
    root = logging.getLogger()
    before = (root.level, list(root.handlers))
    run_migrations(f"sqlite:///{tmp_path}/logging.db")
    assert (root.level, list(root.handlers)) == before


def test_api_reads_the_env_file_in_the_repo_root() -> None:
    """The README tells people to put .env next to .env.example."""
    assert any((Path(path).parent / ".env.example").exists() for path in ENV_FILES)


def test_migrating_an_unreachable_database_raises() -> None:
    with pytest.raises(Exception, match="unable to open database file"):
        run_migrations("sqlite:////no/such/folder/agentwallet.db")


async def test_app_refuses_to_start_when_the_database_is_broken(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(_: str | None = None) -> None:
        raise RuntimeError("database is down")

    monkeypatch.setattr(main_module, "run_migrations", broken)
    with pytest.raises(RuntimeError, match="database is down"):
        async with main_module.lifespan(main_module.app):
            pass


def _snapshot(session: Session) -> dict[str, list[Any]]:
    return {
        "users": sorted(u.email for u in session.scalars(select(User))),
        "policies": [(p.name, p.rule_snapshot) for p in session.scalars(select(Policy))],
        "envelopes": sorted(
            (e.category_code, e.allocated_paise) for e in session.scalars(select(CategoryEnvelope))
        ),
        "keys": sorted(k.key_hash for k in session.scalars(select(AgentApiKey))),
        "items": sorted((i.id, i.amount_paise) for i in session.scalars(select(CatalogItem))),
    }


async def test_sync_and_async_seeding_give_the_same_data(tmp_path: Path) -> None:
    sync_url, async_path = f"sqlite:///{tmp_path}/sync.db", f"{tmp_path}/async.db"
    run_migrations(sync_url)
    run_migrations(f"sqlite:///{async_path}")

    with Session(create_engine(sync_url)) as session:
        seed_demo_data(session)
        expected = _snapshot(session)

    engine = create_async_engine(f"sqlite+aiosqlite:///{async_path}")
    async with AsyncSession(engine) as async_session:
        await async_seed_demo_data(async_session)
        assert await async_session.run_sync(_snapshot) == expected
    await engine.dispose()
