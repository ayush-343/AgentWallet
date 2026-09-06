"""
Integration tests for Alembic migrations and seed data idempotency.
"""

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.models import CatalogItem, Policy, User
from seeds.seed_demo import DEMO_CATALOG_ITEMS, DEMO_POLICY_ID, DEMO_USER_ID, seed_demo_data


def test_migrations_and_seeds(tmp_path: object) -> None:
    # Use temporary sqlite database for migration test
    db_file = f"{tmp_path}/test_migration.db"
    db_url = f"sqlite:///{db_file}"

    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    # 1. Run migrations upgrade head
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url)
    with Session(engine) as session:
        # 2. Run seed script
        seed_res1 = seed_demo_data(session)
        assert seed_res1["user_id"] == str(DEMO_USER_ID)
        assert seed_res1["policy_id"] == str(DEMO_POLICY_ID)
        assert seed_res1["catalog_count"] == len(DEMO_CATALOG_ITEMS)

        # 3. Verify seeded records
        user = session.get(User, DEMO_USER_ID)
        assert user is not None
        assert user.email == "admin@agentwallet.dev"


        policy = session.get(Policy, DEMO_POLICY_ID)
        assert policy is not None
        assert policy.total_limit_paise == 1500000


        items = session.query(CatalogItem).all()
        assert len(items) == len(DEMO_CATALOG_ITEMS)

        # 4. Verify seed idempotency (running again doesn't duplicate or fail)
        seed_res2 = seed_demo_data(session)
        assert seed_res2["catalog_count"] == len(DEMO_CATALOG_ITEMS)
        items_after = session.query(CatalogItem).all()
        assert len(items_after) == len(DEMO_CATALOG_ITEMS)

    # 5. Run migrations downgrade base and verify clean teardown
    command.downgrade(alembic_cfg, "base")

    # 6. Run upgrade again to ensure repeatable setup
    command.upgrade(alembic_cfg, "head")
