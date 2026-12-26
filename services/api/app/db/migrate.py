"""
Database schema setup. Alembic migrations are the only thing that creates tables.
"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config

from app.config import get_settings
from app.db.session import get_sync_db_url

API_ROOT = Path(__file__).resolve().parents[2]


def run_migrations(database_url: str | None = None) -> None:
    """Upgrade the database to the latest schema. Raises if the database is unreachable."""
    url = get_sync_db_url(database_url or get_settings().DATABASE_URL)
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "migrations"))
    # ConfigParser treats % as interpolation, and passwords can contain it.
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    config.attributes["configure_logging"] = False
    command.upgrade(config, "head")
