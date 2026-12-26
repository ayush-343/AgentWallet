"""Initial schema, generated from app/db/models.py.

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-08-22 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(JSONB, "postgresql")


def upgrade() -> None:
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("aggregate_type", sa.String(length=64), nullable=False),
        sa.Column("aggregate_id", sa.String(length=255), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("actor_type", sa.String(length=64), nullable=False),
        sa.Column("actor_id", sa.String(length=255), nullable=True),
        sa.Column("correlation_id", sa.String(length=255), nullable=True),
        sa.Column("payload", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_audit_events_aggregate_created",
        "audit_events",
        ["aggregate_id", "created_at"],
        unique=False,
    )
    op.create_index("ix_audit_events_aggregate_id", "audit_events", ["aggregate_id"], unique=False)
    op.create_index(
        "ix_audit_events_aggregate_type", "audit_events", ["aggregate_type"], unique=False
    )
    op.create_index(
        "ix_audit_events_correlation_id", "audit_events", ["correlation_id"], unique=False
    )
    op.create_index("ix_audit_events_event_type", "audit_events", ["event_type"], unique=False)
    op.create_table(
        "catalog_items",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("merchant_id", sa.String(length=64), nullable=False),
        sa.Column("merchant_name", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("trust_inputs", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_catalog_items_category", "catalog_items", ["category"], unique=False)
    op.create_index("ix_catalog_items_merchant_id", "catalog_items", ["merchant_id"], unique=False)
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "webhook_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_event_id", sa.String(length=255), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("payload", JSON_TYPE, nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_webhook_events_event_type", "webhook_events", ["event_type"], unique=False)
    op.create_index(
        "ix_webhook_events_provider_event_id", "webhook_events", ["provider_event_id"], unique=True
    )
    op.create_table(
        "agent_api_keys",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("key_prefix", sa.String(length=32), nullable=False),
        sa.Column("key_hash", sa.String(length=128), nullable=False),
        sa.Column("allowed_categories", JSON_TYPE, nullable=False),
        sa.Column("max_tx_amount_paise", sa.BigInteger(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_api_keys_key_hash", "agent_api_keys", ["key_hash"], unique=True)
    op.create_index("ix_agent_api_keys_key_prefix", "agent_api_keys", ["key_prefix"], unique=False)
    op.create_index("ix_agent_api_keys_user_id", "agent_api_keys", ["user_id"], unique=False)
    op.create_index("ix_agent_keys_prefix", "agent_api_keys", ["key_prefix"], unique=False)
    op.create_index("ix_agent_keys_user", "agent_api_keys", ["user_id"], unique=False)
    op.create_table(
        "policies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("purpose", sa.String(length=255), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("total_limit_paise", sa.BigInteger(), nullable=False),
        sa.Column("daily_limit_paise", sa.BigInteger(), nullable=False),
        sa.Column("per_transaction_limit_paise", sa.BigInteger(), nullable=False),
        sa.Column("approval_threshold_paise", sa.BigInteger(), nullable=False),
        sa.Column("allowed_categories", JSON_TYPE, nullable=False),
        sa.Column("blocked_categories", JSON_TYPE, nullable=False),
        sa.Column("allowed_merchant_ids", JSON_TYPE, nullable=False),
        sa.Column("new_merchant_requires_approval", sa.Boolean(), nullable=False),
        sa.Column("min_trust_score_auto_approve", sa.Integer(), nullable=False),
        sa.Column("rule_snapshot", JSON_TYPE, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "version", name="uq_policies_user_version"),
    )
    op.create_index("ix_policies_user_id", "policies", ["user_id"], unique=False)
    op.create_index("ix_policies_user_status", "policies", ["user_id", "status"], unique=False)
    op.create_table(
        "agent_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("policy_id", sa.Uuid(), nullable=False),
        sa.Column("agent_key_id", sa.Uuid(), nullable=True),
        sa.Column("input_text", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["agent_key_id"], ["agent_api_keys.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["policy_id"], ["policies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_runs_agent_key_id", "agent_runs", ["agent_key_id"], unique=False)
    op.create_index("ix_agent_runs_correlation_id", "agent_runs", ["correlation_id"], unique=False)
    op.create_index("ix_agent_runs_policy_id", "agent_runs", ["policy_id"], unique=False)
    op.create_index("ix_agent_runs_user_id", "agent_runs", ["user_id"], unique=False)
    op.create_table(
        "category_envelopes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("policy_id", sa.Uuid(), nullable=False),
        sa.Column("category_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("allocated_paise", sa.BigInteger(), nullable=False),
        sa.Column("recurring_period", sa.String(length=32), nullable=False),
        sa.Column("per_tx_limit_paise", sa.BigInteger(), nullable=False),
        sa.Column("auto_approve_threshold_paise", sa.BigInteger(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["policy_id"], ["policies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("policy_id", "category_code", name="uq_policy_category_code"),
    )
    op.create_index(
        "ix_category_envelopes_policy", "category_envelopes", ["policy_id"], unique=False
    )
    op.create_index(
        "ix_category_envelopes_policy_id", "category_envelopes", ["policy_id"], unique=False
    )
    op.create_table(
        "proposals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("policy_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("catalog_item_id", sa.String(length=64), nullable=False),
        sa.Column("item_snapshot", JSON_TYPE, nullable=False),
        sa.Column("purpose_snapshot", sa.String(length=255), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("agent_rationale", sa.Text(), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["catalog_item_id"], ["catalog_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["policy_id"], ["policies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["run_id"], ["agent_runs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_proposals_policy_id", "proposals", ["policy_id"], unique=False)
    op.create_index("ix_proposals_policy_state", "proposals", ["policy_id", "state"], unique=False)
    op.create_index("ix_proposals_run_id", "proposals", ["run_id"], unique=False)
    op.create_index("ix_proposals_user_id", "proposals", ["user_id"], unique=False)
    op.create_table(
        "approvals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("proposal_id"),
    )
    op.create_table(
        "budget_ledger_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("policy_id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["policy_id"], ["policies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_budget_ledger_entries_category", "budget_ledger_entries", ["category"], unique=False
    )
    op.create_index(
        "ix_budget_ledger_entries_policy_id", "budget_ledger_entries", ["policy_id"], unique=False
    )
    op.create_index(
        "ix_budget_ledger_entries_proposal_id",
        "budget_ledger_entries",
        ["proposal_id"],
        unique=False,
    )
    op.create_index("ix_ledger_category", "budget_ledger_entries", ["category"], unique=False)
    op.create_index(
        "ix_ledger_policy_kind_status",
        "budget_ledger_entries",
        ["policy_id", "kind", "status"],
        unique=False,
    )
    op.create_index("ix_ledger_proposal", "budget_ledger_entries", ["proposal_id"], unique=False)
    op.create_table(
        "payment_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("provider_order_id", sa.String(length=255), nullable=True),
        sa.Column("provider_payment_id", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("idempotency_key", sa.String(length=255), nullable=True),
        sa.Column("receipt", sa.String(length=255), nullable=False),
        sa.Column("signature", sa.String(length=512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_payment_attempts_idempotency_key", "payment_attempts", ["idempotency_key"], unique=True
    )
    op.create_index(
        "ix_payment_attempts_proposal_id", "payment_attempts", ["proposal_id"], unique=False
    )
    op.create_index(
        "ix_payment_attempts_provider_order_id",
        "payment_attempts",
        ["provider_order_id"],
        unique=True,
    )
    op.create_index(
        "ix_payment_attempts_provider_payment_id",
        "payment_attempts",
        ["provider_payment_id"],
        unique=True,
    )
    op.create_table(
        "policy_evaluations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=False),
        sa.Column("policy_id", sa.Uuid(), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("reason_codes", JSON_TYPE, nullable=False),
        sa.Column("risk_score", sa.Integer(), nullable=False),
        sa.Column("trust_score", sa.Integer(), nullable=False),
        sa.Column("input_snapshot", JSON_TYPE, nullable=False),
        sa.Column("rule_trace", JSON_TYPE, nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["policy_id"], ["policies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("proposal_id"),
    )
    op.create_index(
        "ix_policy_evaluations_policy_id", "policy_evaluations", ["policy_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_policy_evaluations_policy_id", table_name="policy_evaluations")
    op.drop_table("policy_evaluations")
    op.drop_index("ix_payment_attempts_provider_payment_id", table_name="payment_attempts")
    op.drop_index("ix_payment_attempts_provider_order_id", table_name="payment_attempts")
    op.drop_index("ix_payment_attempts_proposal_id", table_name="payment_attempts")
    op.drop_index("ix_payment_attempts_idempotency_key", table_name="payment_attempts")
    op.drop_table("payment_attempts")
    op.drop_index("ix_ledger_proposal", table_name="budget_ledger_entries")
    op.drop_index("ix_ledger_policy_kind_status", table_name="budget_ledger_entries")
    op.drop_index("ix_ledger_category", table_name="budget_ledger_entries")
    op.drop_index("ix_budget_ledger_entries_proposal_id", table_name="budget_ledger_entries")
    op.drop_index("ix_budget_ledger_entries_policy_id", table_name="budget_ledger_entries")
    op.drop_index("ix_budget_ledger_entries_category", table_name="budget_ledger_entries")
    op.drop_table("budget_ledger_entries")
    op.drop_table("approvals")
    op.drop_index("ix_proposals_user_id", table_name="proposals")
    op.drop_index("ix_proposals_run_id", table_name="proposals")
    op.drop_index("ix_proposals_policy_state", table_name="proposals")
    op.drop_index("ix_proposals_policy_id", table_name="proposals")
    op.drop_table("proposals")
    op.drop_index("ix_category_envelopes_policy_id", table_name="category_envelopes")
    op.drop_index("ix_category_envelopes_policy", table_name="category_envelopes")
    op.drop_table("category_envelopes")
    op.drop_index("ix_agent_runs_user_id", table_name="agent_runs")
    op.drop_index("ix_agent_runs_policy_id", table_name="agent_runs")
    op.drop_index("ix_agent_runs_correlation_id", table_name="agent_runs")
    op.drop_index("ix_agent_runs_agent_key_id", table_name="agent_runs")
    op.drop_table("agent_runs")
    op.drop_index("ix_policies_user_status", table_name="policies")
    op.drop_index("ix_policies_user_id", table_name="policies")
    op.drop_table("policies")
    op.drop_index("ix_agent_keys_user", table_name="agent_api_keys")
    op.drop_index("ix_agent_keys_prefix", table_name="agent_api_keys")
    op.drop_index("ix_agent_api_keys_user_id", table_name="agent_api_keys")
    op.drop_index("ix_agent_api_keys_key_prefix", table_name="agent_api_keys")
    op.drop_index("ix_agent_api_keys_key_hash", table_name="agent_api_keys")
    op.drop_table("agent_api_keys")
    op.drop_index("ix_webhook_events_provider_event_id", table_name="webhook_events")
    op.drop_index("ix_webhook_events_event_type", table_name="webhook_events")
    op.drop_table("webhook_events")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    op.drop_index("ix_catalog_items_merchant_id", table_name="catalog_items")
    op.drop_index("ix_catalog_items_category", table_name="catalog_items")
    op.drop_table("catalog_items")
    op.drop_index("ix_audit_events_event_type", table_name="audit_events")
    op.drop_index("ix_audit_events_correlation_id", table_name="audit_events")
    op.drop_index("ix_audit_events_aggregate_type", table_name="audit_events")
    op.drop_index("ix_audit_events_aggregate_id", table_name="audit_events")
    op.drop_index("ix_audit_events_aggregate_created", table_name="audit_events")
    op.drop_table("audit_events")
