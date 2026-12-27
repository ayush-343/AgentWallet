"""Price history and the audit chain.

Revision ID: 002_money_and_security
Revises: 001_initial_schema
Create Date: 2026-12-26 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "002_money_and_security"
down_revision: str | None = "001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "price_points",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("catalog_item_id", sa.String(length=64), nullable=False),
        sa.Column("observed_on", sa.Date(), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["catalog_item_id"], ["catalog_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("catalog_item_id", "observed_on", name="uq_price_points_item_day"),
    )
    op.add_column(
        "users", sa.Column("audit_sequence", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "users",
        sa.Column("audit_head_hash", sa.String(length=64), nullable=False, server_default=""),
    )
    op.add_column("audit_events", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.add_column("audit_events", sa.Column("sequence", sa.Integer(), nullable=True))
    op.add_column("audit_events", sa.Column("prev_hash", sa.String(length=64), nullable=True))
    op.add_column("audit_events", sa.Column("hash", sa.String(length=64), nullable=True))
    op.create_index(
        "uq_audit_events_user_sequence", "audit_events", ["user_id", "sequence"], unique=True
    )


def downgrade() -> None:
    op.drop_index("uq_audit_events_user_sequence", table_name="audit_events")
    for column in ("hash", "prev_hash", "sequence", "user_id"):
        op.drop_column("audit_events", column)
    op.drop_column("users", "audit_head_hash")
    op.drop_column("users", "audit_sequence")
    op.drop_table("price_points")
