"""
Pydantic schemas for Agent API Key management.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.policy import CategoryCode


class AgentKeyCreate(BaseModel):
    name: str = Field(
        ..., min_length=2, max_length=255, description="Name or identifier of the agent"
    )
    allowed_categories: list[CategoryCode] = Field(
        default_factory=list,
        description=(
            "Category envelopes the agent is authorized to spend in. "
            "Empty = all allowed categories in policy."
        ),
    )
    max_tx_amount_paise: int | None = Field(
        None, ge=100, description="Optional per-transaction cap for this key in paise"
    )
    expires_at: datetime | None = Field(None, description="Optional expiration date")


class AgentKeyCreatedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    key_prefix: str
    raw_key: str
    allowed_categories: list[str]
    max_tx_amount_paise: int | None = None
    is_active: bool
    created_at: datetime
    expires_at: datetime | None = None


class AgentKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    key_prefix: str
    allowed_categories: list[str]
    max_tx_amount_paise: int | None = None
    is_active: bool
    last_used_at: datetime | None = None
    created_at: datetime
    expires_at: datetime | None = None
