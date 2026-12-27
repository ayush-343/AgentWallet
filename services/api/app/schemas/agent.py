"""
Pydantic schemas for Agent runs, Proposals, Approvals, and Audit logs.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import (
    ActorType,
    AgentRunState,
    AggregateType,
    ApprovalDecision,
    PolicyDecision,
    ProposalState,
    ReasonCode,
)
from app.schemas.payment import PaymentSummary


class AgentRunRequest(BaseModel):
    policy_id: uuid.UUID = Field(..., description="The policy to buy under")
    request: str = Field(
        ..., min_length=1, max_length=1000, description="What to buy, in plain words"
    )
    catalog_item_id: str | None = Field(
        default=None, description="Buy this item. Leave it out and the agent chooses one."
    )
    quantity: int | None = Field(
        default=None, ge=1, le=1000, description="How many, when catalog_item_id is given"
    )
    provider: Literal["deterministic", "ollama", "claude"] | None = Field(
        default=None, description="Who reads the request. The server's LLM_PROVIDER by default."
    )
    model: str | None = Field(
        default=None, max_length=128, description="Another model of that provider"
    )
    agent_key_id: uuid.UUID | None = Field(
        default=None, description="Buy as this agent, within its limits"
    )
    is_price_surge: bool = Field(
        default=False, description="The caller saw a sudden price rise and wants a person to look"
    )
    run_id: uuid.UUID | None = Field(
        default=None, description="Pick the run's id, to follow its steps while it works"
    )


class AgentStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int
    kind: str
    name: str
    input: dict[str, Any]
    output: dict[str, Any]
    duration_ms: int
    input_tokens: int | None
    output_tokens: int | None


class Suggestion(BaseModel):
    """Another item that the policy would allow, after a purchase was denied."""

    item_id: str
    item_name: str
    quantity: int
    amount_paise: int
    decision: PolicyDecision


class AgentRunDetail(BaseModel):
    """A run and what the agent has done so far. It may still be working."""

    run_id: uuid.UUID
    state: AgentRunState
    request: str
    provider: str
    model: str | None
    answer: str | None
    suggestion: Suggestion | None
    steps: list[AgentStepResponse]
    proposal_id: uuid.UUID | None
    created_at: datetime


class AgentRunResponse(BaseModel):
    """A finished run. Everything after `steps` is empty if the agent proposed nothing."""

    run_id: uuid.UUID
    provider: str
    model: str | None
    answer: str | None
    suggestion: Suggestion | None
    steps: list[AgentStepResponse]
    proposal_id: uuid.UUID | None = None
    state: ProposalState | None = None
    decision: PolicyDecision | None = None
    reason_codes: list[ReasonCode] = Field(default_factory=list)
    explanations: list[str] = Field(default_factory=list)
    risk_score: int | None = None
    trust_score: int | None = None
    next_action: str = "NONE"
    quantity: int | None = None
    amount_paise: int | None = None
    currency: str | None = None
    item_name: str | None = None
    category: str | None = None
    merchant_name: str | None = None
    agent_rationale: str | None = None
    rule_trace: list[dict[str, Any]] = Field(default_factory=list)


class ModelOption(BaseModel):
    provider: str
    model: str | None
    is_default: bool
    ready: bool
    note: str | None = None


class PolicyEvaluationSummary(BaseModel):
    decision: PolicyDecision
    reason_codes: list[ReasonCode]
    explanations: list[str] = Field(default_factory=list)
    rule_trace: list[dict[str, Any]] = Field(default_factory=list)
    risk_score: int
    trust_score: int
    created_at: datetime


class ApprovalSummary(BaseModel):
    decision: ApprovalDecision
    reason: str | None
    decided_at: datetime


class ProposalDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    policy_id: uuid.UUID
    user_id: uuid.UUID
    catalog_item_id: str
    item_snapshot: dict[str, Any]
    purpose_snapshot: str
    quantity: int
    amount_paise: int
    currency: str
    agent_rationale: str
    state: ProposalState
    created_at: datetime
    updated_at: datetime
    evaluation: PolicyEvaluationSummary | None = None
    approval: ApprovalSummary | None = None
    payment: PaymentSummary | None = None


class ApprovalActionRequest(BaseModel):
    reason: str | None = Field(
        default=None, max_length=500, description="Optional rejection or approval reason"
    )


class ApprovalResponse(BaseModel):
    proposal_id: uuid.UUID
    decision: ApprovalDecision
    state: ProposalState
    reason: str | None
    decided_at: datetime


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sequence: int | None
    hash: str | None
    aggregate_type: AggregateType
    aggregate_id: str
    event_type: str
    actor_type: ActorType
    actor_id: str | None
    correlation_id: str | None
    payload: dict[str, Any]
    created_at: datetime
