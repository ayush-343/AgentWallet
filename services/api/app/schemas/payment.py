"""
Pydantic schemas for Razorpay checkout, verification, and webhook payloads.
"""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.domain.enums import PaymentAttemptStatus, ProposalState


class CheckoutResponse(BaseModel):
    proposal_id: uuid.UUID
    order_id: str
    amount_paise: int
    currency: str
    key_id: str
    receipt: str
    item_name: str
    notes: dict[str, str] = Field(default_factory=dict)
    simulated: bool = Field(..., description="True when no Razorpay keys are set")


class SimulatePaymentRequest(BaseModel):
    outcome: Literal["success", "failure"]


class PaymentSummary(BaseModel):
    order_id: str | None
    payment_id: str | None
    status: PaymentAttemptStatus
    simulated: bool


class PaymentVerifyRequest(BaseModel):
    proposal_id: uuid.UUID
    razorpay_payment_id: str = Field(..., min_length=1)
    razorpay_order_id: str = Field(..., min_length=1)
    razorpay_signature: str = Field(..., min_length=1)


class PaymentVerifyResponse(BaseModel):
    proposal_id: uuid.UUID
    payment_id: str
    order_id: str
    state: ProposalState
    status: PaymentAttemptStatus
    amount_paise: int
    currency: str


class WebhookResponse(BaseModel):
    status: str
    event_id: str
    event_type: str | None = None
