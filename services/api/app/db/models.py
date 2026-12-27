"""
SQLAlchemy models matching DATABASE_SCHEMA.md.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base, TimestampMixin, UTCDateTime, utc_now

# Fallback to standard JSON type on SQLite for in-memory tests, JSONB on PostgreSQL
JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Where this owner's audit chain ends. See app/audit/service.py.
    audit_sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    audit_head_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)

    policies: Mapped[list[Policy]] = relationship("Policy", back_populates="user")
    agent_runs: Mapped[list[AgentRun]] = relationship("AgentRun", back_populates="user")
    proposals: Mapped[list[Proposal]] = relationship("Proposal", back_populates="user")
    agent_api_keys: Mapped[list[AgentApiKey]] = relationship(
        "AgentApiKey", back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )


class Policy(Base, TimestampMixin):
    __tablename__ = "policies"
    __table_args__ = (
        UniqueConstraint("user_id", "version", name="uq_policies_user_version"),
        Index("ix_policies_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    purpose: Mapped[str] = mapped_column(String(255), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)

    total_limit_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    daily_limit_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    per_transaction_limit_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    approval_threshold_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)

    allowed_categories: Mapped[list[str]] = mapped_column(JSON_TYPE, default=list, nullable=False)
    blocked_categories: Mapped[list[str]] = mapped_column(JSON_TYPE, default=list, nullable=False)
    allowed_merchant_ids: Mapped[list[str]] = mapped_column(JSON_TYPE, default=list, nullable=False)
    new_merchant_requires_approval: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    min_trust_score_auto_approve: Mapped[int] = mapped_column(Integer, default=70, nullable=False)
    rule_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, default=dict, nullable=False)

    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    user: Mapped[User] = relationship("User", back_populates="policies")
    proposals: Mapped[list[Proposal]] = relationship("Proposal", back_populates="policy")
    ledger_entries: Mapped[list[BudgetLedgerEntry]] = relationship(
        "BudgetLedgerEntry", back_populates="policy"
    )
    envelopes: Mapped[list[CategoryEnvelope]] = relationship(
        "CategoryEnvelope", back_populates="policy", cascade="all, delete-orphan", lazy="selectin"
    )


class AgentRun(Base, TimestampMixin):
    __tablename__ = "agent_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("policies.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    agent_key_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("agent_api_keys.id", ondelete="SET NULL"), nullable=True, index=True
    )
    input_text: Mapped[str] = mapped_column(Text, nullable=False)
    # Who chose the item: "ollama", "claude", "deterministic" (word matching) or "caller"
    provider: Mapped[str] = mapped_column(String(64), default="deterministic", nullable=False)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggestion: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE, nullable=True)
    state: Mapped[str] = mapped_column(String(32), default="CREATED", nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)

    user: Mapped[User] = relationship("User", back_populates="agent_runs")
    proposals: Mapped[list[Proposal]] = relationship("Proposal", back_populates="agent_run")
    agent_key: Mapped[AgentApiKey | None] = relationship("AgentApiKey", lazy="selectin")
    steps: Mapped[list[AgentStep]] = relationship("AgentStep", order_by="AgentStep.position")


class AgentStep(Base):
    """One model call or tool call in a run."""

    __tablename__ = "agent_steps"
    __table_args__ = (UniqueConstraint("run_id", "position", name="uq_agent_steps_run_position"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    input: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    output: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)


class CatalogItem(Base, TimestampMixin):
    __tablename__ = "catalog_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    merchant_name: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    trust_inputs: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, default=dict, nullable=False)

    proposals: Mapped[list[Proposal]] = relationship("Proposal", back_populates="catalog_item")


class PricePoint(Base):
    """What an item cost on one day."""

    __tablename__ = "price_points"
    __table_args__ = (
        UniqueConstraint("catalog_item_id", "observed_on", name="uq_price_points_item_day"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    catalog_item_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("catalog_items.id", ondelete="CASCADE"), nullable=False
    )
    observed_on: Mapped[date] = mapped_column(Date, nullable=False)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)


class Proposal(Base, TimestampMixin):
    __tablename__ = "proposals"
    __table_args__ = (Index("ix_proposals_policy_state", "policy_id", "state"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("agent_runs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("policies.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    catalog_item_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("catalog_items.id", ondelete="RESTRICT"), nullable=False
    )

    item_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    purpose_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    # The total for all of them
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    agent_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)

    user: Mapped[User] = relationship("User", back_populates="proposals")
    policy: Mapped[Policy] = relationship("Policy", back_populates="proposals")
    agent_run: Mapped[AgentRun] = relationship("AgentRun", back_populates="proposals")
    catalog_item: Mapped[CatalogItem] = relationship("CatalogItem", back_populates="proposals")
    evaluation: Mapped[PolicyEvaluation | None] = relationship(
        "PolicyEvaluation", back_populates="proposal", uselist=False
    )
    approval: Mapped[Approval | None] = relationship(
        "Approval", back_populates="proposal", uselist=False
    )
    ledger_entries: Mapped[list[BudgetLedgerEntry]] = relationship(
        "BudgetLedgerEntry", back_populates="proposal"
    )
    payment_attempts: Mapped[list[PaymentAttempt]] = relationship(
        "PaymentAttempt", back_populates="proposal"
    )


class PolicyEvaluation(Base):
    __tablename__ = "policy_evaluations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("proposals.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("policies.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    policy_version: Mapped[int] = mapped_column(Integer, nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_codes: Mapped[list[str]] = mapped_column(JSON_TYPE, default=list, nullable=False)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    trust_score: Mapped[int] = mapped_column(Integer, nullable=False)
    input_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    rule_trace: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON_TYPE, default=list, nullable=False
    )
    evaluated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)

    proposal: Mapped[Proposal] = relationship("Proposal", back_populates="evaluation")


class BudgetLedgerEntry(Base):
    __tablename__ = "budget_ledger_entries"
    __table_args__ = (
        Index("ix_ledger_policy_kind_status", "policy_id", "kind", "status"),
        Index("ix_ledger_proposal", "proposal_id"),
        Index("ix_ledger_category", "category"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("policies.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("proposals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    category: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # RESERVE, RELEASE, CAPTURE
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="ACTIVE", nullable=False
    )  # ACTIVE, RELEASED, CAPTURED, EXPIRED
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)

    policy: Mapped[Policy] = relationship("Policy", back_populates="ledger_entries")
    proposal: Mapped[Proposal] = relationship("Proposal", back_populates="ledger_entries")


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("proposals.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)  # APPROVED, REJECTED
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)

    proposal: Mapped[Proposal] = relationship("Proposal", back_populates="approval")


class PaymentAttempt(Base, TimestampMixin):
    __tablename__ = "payment_attempts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("proposals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(64), default="razorpay", nullable=False)
    provider_order_id: Mapped[str | None] = mapped_column(
        String(255), unique=True, nullable=True, index=True
    )
    provider_payment_id: Mapped[str | None] = mapped_column(
        String(255), unique=True, nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="CREATED", nullable=False)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(
        String(255), unique=True, nullable=True, index=True
    )
    receipt: Mapped[str] = mapped_column(String(255), nullable=False)
    signature: Mapped[str | None] = mapped_column(String(512), nullable=True)

    proposal: Mapped[Proposal] = relationship("Proposal", back_populates="payment_attempts")


class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    provider_event_id: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="RECEIVED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_aggregate_created", "aggregate_id", "created_at"),
        Index("uq_audit_events_user_sequence", "user_id", "sequence", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # The chain. Only records from before it existed lack these.
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    sequence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prev_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    aggregate_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    aggregate_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    actor_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)


class CategoryEnvelope(Base, TimestampMixin):
    __tablename__ = "category_envelopes"
    __table_args__ = (
        UniqueConstraint("policy_id", "category_code", name="uq_policy_category_code"),
        Index("ix_category_envelopes_policy", "policy_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("policies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    allocated_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    recurring_period: Mapped[str] = mapped_column(String(32), default="MONTHLY", nullable=False)
    per_tx_limit_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    auto_approve_threshold_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    policy: Mapped[Policy] = relationship("Policy", back_populates="envelopes")


class AgentApiKey(Base, TimestampMixin):
    __tablename__ = "agent_api_keys"
    __table_args__ = (
        Index("ix_agent_keys_user", "user_id"),
        Index("ix_agent_keys_prefix", "key_prefix"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    allowed_categories: Mapped[list[str]] = mapped_column(JSON_TYPE, default=list, nullable=False)
    max_tx_amount_paise: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    user: Mapped[User] = relationship("User", back_populates="agent_api_keys")

    @property
    def is_usable(self) -> bool:
        return self.is_active and (self.expires_at is None or self.expires_at > utc_now())
