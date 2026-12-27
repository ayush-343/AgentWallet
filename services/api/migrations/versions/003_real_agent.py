"""Agent steps, the model behind a run, quantities and item descriptions.

Revision ID: 003_real_agent
Revises: 002_money_and_security
Create Date: 2026-12-26 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "003_real_agent"
down_revision: str | None = "002_money_and_security"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "agent_steps",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("input", JSON_TYPE, nullable=False),
        sa.Column("output", JSON_TYPE, nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["agent_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "position", name="uq_agent_steps_run_position"),
    )
    op.add_column("agent_runs", sa.Column("model", sa.String(length=128), nullable=True))
    op.add_column("agent_runs", sa.Column("answer", sa.Text(), nullable=True))
    op.add_column("agent_runs", sa.Column("suggestion", JSON_TYPE, nullable=True))
    op.add_column(
        "proposals", sa.Column("quantity", sa.Integer(), nullable=False, server_default="1")
    )
    op.add_column(
        "catalog_items", sa.Column("description", sa.Text(), nullable=False, server_default="")
    )


def downgrade() -> None:
    op.drop_column("catalog_items", "description")
    op.drop_column("proposals", "quantity")
    for column in ("suggestion", "answer", "model"):
        op.drop_column("agent_runs", column)
    op.drop_table("agent_steps")
