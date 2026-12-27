"""
Pydantic schemas for Agent runs, Proposals, Approvals, and Audit logs.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import (
    ActorType,
    AggregateType,
    ApprovalDecision,
    PolicyDecision,
    ProposalState,
    ReasonCode,
)
from app.schemas.payment import PaymentSummary


class AgentRunRequest(BaseModel):
    policy_id: uuid.UUID = Field(..., description="Target policy ID for evaluation")
    request: str = Field(
        ..., min_length=1, max_length=1000, description="Natural language purchase request"
    )
    catalog_item_id: str | None = Field(
        default=None, description="Optional explicit catalog item ID"
    )
    provider: str | None = Field(
        default=None, description="Optional LLM provider override ('deterministic' or 'ollama')"
    )
    model: str | None = Field(
        default=None, description="Optional Ollama model name (e.g. 'llama3:latest', 'mistral')"
    )
    agent_key_id: uuid.UUID | None = Field(
        default=None,
        description="Optional Agent API Key ID associating this run with an agent identity",
    )
    is_price_surge: bool = Field(
        default=False,
        description="Flag indicating whether external agent flagged a sudden price surge",
    )


class AgentRunResponse(BaseModel):
    run_id: uuid.UUID
    proposal_id: uuid.UUID
    state: ProposalState
    decision: PolicyDecision
    reason_codes: list[ReasonCode]
    explanations: list[str]
    risk_score: int
    trust_score: int
    next_action: str
    amount_paise: int
    currency: str
    item_name: str
    category: str | None = None
    merchant_name: str
    agent_rationale: str
    rule_trace: list[dict[str, Any]] = Field(default_factory=list)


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
