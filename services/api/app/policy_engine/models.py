"""
Data models and value objects for the pure Policy Engine evaluator.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.domain.enums import PolicyDecision, PolicyStatus, ReasonCode


@dataclass(frozen=True)
class CategoryEnvelopeSnapshot:
    """Snapshot of a category envelope guardrail."""

    category_code: str
    name: str
    allocated_paise: int
    recurring_period: str
    per_tx_limit_paise: int
    auto_approve_threshold_paise: int
    is_active: bool = True


@dataclass(frozen=True)
class PolicySnapshot:
    """Immutable snapshot of a policy at evaluation time."""

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    version: int
    status: PolicyStatus
    purpose: str
    currency: str
    total_limit_paise: int
    daily_limit_paise: int
    per_transaction_limit_paise: int
    approval_threshold_paise: int
    allowed_categories: list[str]
    blocked_categories: list[str]
    allowed_merchant_ids: list[str]
    new_merchant_requires_approval: bool
    min_trust_score_auto_approve: int
    expires_at: datetime | None = None
    rule_snapshot: dict[str, Any] = field(default_factory=dict)
    envelopes: list[CategoryEnvelopeSnapshot] = field(default_factory=list)


@dataclass(frozen=True)
class NormalizedProposal:
    """Normalized candidate purchase proposal."""

    proposal_id: uuid.UUID
    catalog_item_id: str
    item_name: str
    category: str
    merchant_id: str
    merchant_name: str
    amount_paise: int
    currency: str
    purpose: str
    agent_rationale: str
    merchant_purchases: int = 0
    is_verified_merchant: bool = True
    is_high_risk_category: bool = False
    usual_price_paise: int | None = None
    agent_reported_surge: bool = False
    user_requested_review: bool = False
    agent_allowed_categories: list[str] | None = None
    agent_max_tx_amount_paise: int | None = None


@dataclass(frozen=True)
class LedgerSummarySnapshot:
    """Budget ledger status at evaluation time."""

    total_reserved_paise: int
    total_captured_paise: int
    daily_spent_paise: int
    category_spent_paise: dict[str, int] = field(default_factory=dict)
    category_reserved_paise: dict[str, int] = field(default_factory=dict)

    @property
    def total_committed_paise(self) -> int:
        return self.total_reserved_paise + self.total_captured_paise

    def get_category_committed_paise(self, category: str) -> int:
        return self.category_spent_paise.get(category, 0) + self.category_reserved_paise.get(
            category, 0
        )


@dataclass(frozen=True)
class RuleTraceItem:
    rule_name: str
    passed: bool
    decision: PolicyDecision
    reason_code: ReasonCode | None
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EvaluationResult:
    """Deterministic output of policy evaluation."""

    decision: PolicyDecision
    reason_codes: list[ReasonCode]
    risk_score: int
    trust_score: int
    rule_trace: list[RuleTraceItem]
    input_snapshot: dict[str, Any]
