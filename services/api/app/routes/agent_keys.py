"""
FastAPI route handlers for Agent API Key management.
"""

from __future__ import annotations

import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.models import AgentApiKey, User
from app.dependencies import DEMO_USER_ID, get_current_user, get_db
from app.domain.enums import ActorType, AggregateType

from app.repositories.agent_key_repo import AgentKeyRepository, hash_api_key
from app.schemas.agent_key import (
    AgentKeyCreate,
    AgentKeyCreatedResponse,
    AgentKeyResponse,
)

router = APIRouter(prefix="/api/v1/agent-keys", tags=["Agent Keys"])



@router.post(
    "",
    response_model=AgentKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new scoped Agent API Key",
)
async def create_agent_key(
    payload: AgentKeyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentKeyCreatedResponse:
    repo = AgentKeyRepository(db)
    audit_service = AuditService(db)

    # Generate secure random token
    raw_secret = secrets.token_hex(24)
    raw_key = f"agw_live_{raw_secret}"
    key_prefix = f"agw_live_{raw_secret[:6]}..."
    key_hash = hash_api_key(raw_key)

    api_key_record = AgentApiKey(
        user_id=current_user.id,
        name=payload.name,
        key_prefix=key_prefix,
        key_hash=key_hash,
        allowed_categories=payload.allowed_categories,
        max_tx_amount_paise=payload.max_tx_amount_paise,
        is_active=True,
        expires_at=payload.expires_at,
    )
    await repo.create(api_key_record)
    await db.commit()
    await db.refresh(api_key_record)

    await audit_service.log_event(
        aggregate_type=AggregateType.AGENT_KEY,
        aggregate_id=str(api_key_record.id),
        event_type="AGENT_KEY_CREATED",
        actor_type=ActorType.USER,
        actor_id=str(current_user.id),
        payload={
            "key_id": str(api_key_record.id),
            "name": payload.name,
            "key_prefix": key_prefix,
            "allowed_categories": payload.allowed_categories,
            "max_tx_amount_paise": payload.max_tx_amount_paise,
        },
    )
    await db.commit()

    return AgentKeyCreatedResponse(
        id=api_key_record.id,
        name=api_key_record.name,
        key_prefix=api_key_record.key_prefix,
        raw_key=raw_key,
        allowed_categories=api_key_record.allowed_categories,
        max_tx_amount_paise=api_key_record.max_tx_amount_paise,
        is_active=api_key_record.is_active,
        created_at=api_key_record.created_at,
        expires_at=api_key_record.expires_at,
    )


@router.get(
    "",
    response_model=list[AgentKeyResponse],
    summary="List all Agent API Keys for current user",
)
async def list_agent_keys(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AgentKeyResponse]:
    repo = AgentKeyRepository(db)
    keys = await repo.list_by_user(current_user.id)
    if not keys and current_user.id != DEMO_USER_ID:
        keys = await repo.list_by_user(DEMO_USER_ID)
    return [
        AgentKeyResponse(
            id=k.id,
            name=k.name,
            key_prefix=k.key_prefix,
            allowed_categories=k.allowed_categories,
            max_tx_amount_paise=k.max_tx_amount_paise,
            is_active=k.is_active,
            last_used_at=k.last_used_at,
            created_at=k.created_at,
            expires_at=k.expires_at,
        )
        for k in keys
    ]


@router.delete(
    "/{key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke an Agent API Key",
)
async def revoke_agent_key(
    key_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    repo = AgentKeyRepository(db)
    audit_service = AuditService(db)

    key = await repo.get_by_id_and_user(key_id, current_user.id)
    if not key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent API key not found",
        )

    key.is_active = False
    await db.commit()

    await audit_service.log_event(
        aggregate_type=AggregateType.AGENT_KEY,
        aggregate_id=str(key.id),
        event_type="AGENT_KEY_REVOKED",
        actor_type=ActorType.USER,
        actor_id=str(current_user.id),
        payload={
            "key_id": str(key.id),
            "name": key.name,
            "key_prefix": key.key_prefix,
        },
    )
    await db.commit()

