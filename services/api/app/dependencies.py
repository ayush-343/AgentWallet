"""
FastAPI dependency injection providers.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Cookie, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.auth import SESSION_COOKIE, read_session
from app.db.models import AgentApiKey, User
from app.db.session import AsyncSessionLocal
from app.ledger.service import LedgerService
from app.repositories.agent_key_repo import AgentKeyRepository
from app.services.policy_service import PolicyService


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


@dataclass(frozen=True)
class Caller:
    """Whose wallet this is, and which agent is acting. `agent_key` is None for a person."""

    user: User
    agent_key: AgentApiKey | None = None


def _unauthorized(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail={"code": code, "message": message}
    )


async def get_caller(
    db: AsyncSession = Depends(get_db),
    authorization: str | None = Header(default=None),
    x_agent_key: str | None = Header(default=None),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> Caller:
    """
    Identify the caller from an agent key or a dashboard session.
    A key that does not work is refused, never replaced by the session.
    """
    raw_key = x_agent_key
    if raw_key is None and authorization is not None:
        raw_key = authorization.removeprefix("Bearer ").removeprefix("bearer ")

    if raw_key is not None:
        key = await AgentKeyRepository(db).get_usable_by_raw_key(raw_key.strip())
        user = await db.get(User, key.user_id) if key else None
        if not key or not user:
            raise _unauthorized(
                "INVALID_AGENT_KEY", "This agent key is invalid, revoked or expired."
            )
        # Committed now, so parallel requests with one key do not wait on each other.
        key.last_used_at = datetime.now(UTC)
        await db.commit()
        return Caller(user=user, agent_key=key)

    user_id = read_session(session_cookie)
    user = await db.get(User, user_id) if user_id else None
    if not user:
        raise _unauthorized("UNAUTHENTICATED", "Sign in, or send an agent key.")
    return Caller(user=user)


async def get_owner(caller: Caller = Depends(get_caller)) -> User:
    """For decisions only a person may make. Agents are refused."""
    if caller.agent_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "HUMAN_REQUIRED",
                "message": "Only a signed-in person can do this. Agent keys cannot.",
            },
        )
    return caller.user


async def get_policy_service(db: AsyncSession = Depends(get_db)) -> PolicyService:
    return PolicyService(db)


async def get_ledger_service(db: AsyncSession = Depends(get_db)) -> LedgerService:
    return LedgerService(db)


async def get_audit_service(db: AsyncSession = Depends(get_db)) -> AuditService:
    return AuditService(db)
