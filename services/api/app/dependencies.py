"""
FastAPI dependency injection providers.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from datetime import UTC, datetime

from app.audit.service import AuditService
from app.db.models import AgentApiKey, User
from app.db.session import AsyncSessionLocal
from app.ledger.service import LedgerService
from app.repositories.agent_key_repo import AgentKeyRepository
from app.services.policy_service import PolicyService

DEMO_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Provide an async database session per request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def get_authenticated_agent_key(
    db: AsyncSession = Depends(get_db),
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_agent_key: str | None = Header(default=None, alias="X-Agent-Key"),
) -> AgentApiKey | None:
    """Extract and validate Agent API Key from header if provided."""
    raw_key = None
    if x_agent_key:
        raw_key = x_agent_key.strip()
    elif authorization and authorization.lower().startswith("bearer "):
        raw_key = authorization[7:].strip()

    if not raw_key or not raw_key.startswith("agw_"):
        return None

    repo = AgentKeyRepository(db)
    key = await repo.get_by_raw_key(raw_key)
    if key and key.is_active:
        key.last_used_at = datetime.now(UTC)
        await db.flush()
        return key
    return None


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    x_user_id: str | None = Header(default=None, alias="X-User-ID"),
    x_user_email: str | None = Header(default=None, alias="X-User-Email"),
    x_user_name: str | None = Header(default=None, alias="X-User-Name"),
    agent_key: AgentApiKey | None = Depends(get_authenticated_agent_key),
) -> User:
    """
    Authenticate the current user.
    Uses authenticated AgentApiKey user if key is valid,
    uses X-User-Email header to find/create user,
    uses X-User-ID header if supplied, otherwise defaults to primary user.
    """
    if agent_key:
        user = await db.get(User, agent_key.user_id)
        if user:
            return user

    if x_user_email:
        from sqlalchemy import select
        stmt = select(User).where(User.email == x_user_email.strip().lower())
        res = await db.execute(stmt)
        user = res.scalar_one_or_none()
        if user:
            if x_user_name and user.display_name != x_user_name.strip():
                user.display_name = x_user_name.strip()
                await db.flush()
            return user
        
        # Check if demo user exists before creating an orphaned unseeded user
        demo_user = await db.get(User, DEMO_USER_ID)
        if demo_user:
            return demo_user

        # Auto-create user by email
        new_user = User(
            id=uuid.uuid4(),
            email=x_user_email.strip().lower(),
            display_name=x_user_name.strip() if x_user_name else x_user_email.split("@")[0].title(),
        )
        db.add(new_user)
        await db.flush()
        return new_user

    user_id = DEMO_USER_ID
    if x_user_id:
        try:
            user_id = uuid.UUID(x_user_id)
        except ValueError as err:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "UNAUTHENTICATED", "message": "Invalid user ID format"},
            ) from err

    user = await db.get(User, user_id)
    if not user:
        demo_user = await db.get(User, DEMO_USER_ID)
        if demo_user:
            return demo_user
        # Create user if it doesn't exist yet for test/demo convenience
        user = User(
            id=user_id,
            email=f"user_{user_id}@agentwallet.local",
            display_name="Authenticated User",
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

    return user



async def get_policy_service(db: AsyncSession = Depends(get_db)) -> PolicyService:
    return PolicyService(db)


async def get_ledger_service(db: AsyncSession = Depends(get_db)) -> LedgerService:
    return LedgerService(db)


async def get_audit_service(db: AsyncSession = Depends(get_db)) -> AuditService:
    return AuditService(db)

