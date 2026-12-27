"""
Pydantic schemas for Policy entities, requests, responses, and evaluation traces.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.domain.enums import PolicyDecision, PolicyStatus, ReasonCode, RecurringPeriod

# Spending is recorded in lower case, so every limit must be too, or it would never match.
CategoryCode = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=64)
]


class CategoryEnvelopeCreate(BaseModel):
    category_code: CategoryCode = Field(..., description="Category code (e.g. cloud_compute)")
    name: str = Field(
        ..., min_length=1, max_length=255, description="Display name for the envelope"
    )
    allocated_paise: int = Field(..., gt=0, description="Allocated amount in paise")
    recurring_period: RecurringPeriod = Field(
        default=RecurringPeriod.MONTHLY, description="How often the envelope refills"
    )
    per_tx_limit_paise: int = Field(..., gt=0, description="Max spend for a single transaction")
    auto_approve_threshold_paise: int = Field(
        ..., ge=0, description="Threshold below which purchases are auto-approved"
    )
    is_active: bool = Field(default=True)


class CategoryEnvelopeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category_code: str
    name: str
    allocated_paise: int
    recurring_period: str
    per_tx_limit_paise: int
    auto_approve_threshold_paise: int
    is_active: bool
    spent_paise: int = 0
    reserved_paise: int = 0
    available_paise: int = 0


class PolicyBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Human-readable policy name")
    purpose: str = Field(
        ..., min_length=1, max_length=255, description="Delegated spending purpose"
    )
    currency: str = Field(
        default="INR", min_length=3, max_length=3, description="ISO currency code"
    )
    total_limit_paise: int = Field(..., gt=0, description="Total lifetime spending cap in paise")
    daily_limit_paise: int = Field(..., gt=0, description="Daily spending cap in paise")
    per_transaction_limit_paise: int = Field(
        ..., gt=0, description="Per-transaction spending cap in paise"
    )
    approval_threshold_paise: int = Field(
        ..., gt=0, description="Transactions above this amount require human approval"
    )
    allowed_categories: list[CategoryCode] = Field(
        default_factory=list, description="List of allowed product categories"
    )
    blocked_categories: list[CategoryCode] = Field(
        default_factory=list, description="List of blocked product categories"
    )
    allowed_merchant_ids: list[str] = Field(
        default_factory=list, description="List of pre-approved merchant identifiers"
    )
    new_merchant_requires_approval: bool = Field(
        default=True, description="Whether first-time merchants trigger human approval"
    )
    min_trust_score_auto_approve: int = Field(
        default=70, ge=0, le=100, description="Minimum trust score required for auto-approval"
    )
    expires_at: datetime | None = Field(
        default=None, description="Optional UTC expiration timestamp"
    )


class PolicyCreate(PolicyBase):
    envelopes: list[CategoryEnvelopeCreate] = Field(
        default_factory=list, description="Granular category envelope allocations"
    )

    @model_validator(mode="after")
    def one_envelope_per_category(self) -> PolicyCreate:
        codes = [envelope.category_code for envelope in self.envelopes]
        if len(codes) != len(set(codes)):
            raise ValueError("Each category can have only one envelope.")
        return self


class PolicyResponse(PolicyBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    version: int
    status: PolicyStatus
    rule_snapshot: dict[str, Any]
    envelopes: list[CategoryEnvelopeResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class BudgetStateResponse(BaseModel):
    policy_id: uuid.UUID
    total_limit_paise: int
    daily_limit_paise: int
    per_transaction_limit_paise: int
    total_reserved_paise: int
    total_captured_paise: int
    total_committed_paise: int
    available_budget_paise: int
    daily_spent_paise: int
    daily_remaining_paise: int
    envelopes: list[CategoryEnvelopeResponse] = Field(default_factory=list)


class RuleTraceItemResponse(BaseModel):
    rule_name: str
    passed: bool
    decision: PolicyDecision
    reason_code: ReasonCode | None
    explanation: str
    details: dict[str, Any] = Field(default_factory=dict)


class PolicyEvaluationResponse(BaseModel):
    decision: PolicyDecision
    reason_codes: list[ReasonCode]
    explanations: list[str]
    risk_score: int
    trust_score: int
    rule_trace: list[RuleTraceItemResponse]
    input_snapshot: dict[str, Any]
