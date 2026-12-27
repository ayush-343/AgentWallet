"""
Signing in to the dashboard, and the owner's profile.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    SESSION_COOKIE,
    SESSION_SECONDS,
    create_session,
    password_matches,
    read_session,
)
from app.config import DEMO_PASSWORD, get_settings
from app.db.models import User
from app.dependencies import get_db, get_owner
from app.payment.adapter import RazorpayPaymentAdapter
from seeds.seed_demo import DEMO_USER_ID, ensure_owner

router = APIRouter(tags=["Authentication"])


class LoginRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=200)


class SessionInfo(BaseModel):
    signed_in: bool
    demo_mode: bool
    demo_password: str | None
    payments_simulated: bool


class UserProfileUpdate(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=100)


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    created_at: datetime


@router.get("/api/v1/auth/session", response_model=SessionInfo)
async def get_session_info(
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> SessionInfo:
    """What the dashboard needs to know before and after signing in. Open to everyone."""
    settings = get_settings()
    show_password = settings.DEMO_MODE and settings.OWNER_PASSWORD == DEMO_PASSWORD
    return SessionInfo(
        signed_in=read_session(session_cookie) is not None,
        demo_mode=settings.DEMO_MODE,
        demo_password=DEMO_PASSWORD if show_password else None,
        payments_simulated=RazorpayPaymentAdapter().is_simulated,
    )


@router.post("/api/v1/auth/login", response_model=UserProfileResponse)
async def login(
    credentials: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> User:
    if not password_matches(credentials.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "WRONG_PASSWORD", "message": "That password is not right."},
        )
    await db.run_sync(ensure_owner)
    await db.commit()
    owner = await db.get_one(User, DEMO_USER_ID)
    response.set_cookie(
        SESSION_COOKIE,
        create_session(owner.id),
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=get_settings().APP_ENV == "production",
    )
    return owner


@router.post("/api/v1/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax")


@router.get("/api/v1/users/me", response_model=UserProfileResponse)
async def get_my_profile(owner: User = Depends(get_owner)) -> User:
    return owner


@router.patch("/api/v1/users/me", response_model=UserProfileResponse)
async def update_my_profile(
    update: UserProfileUpdate,
    owner: User = Depends(get_owner),
    db: AsyncSession = Depends(get_db),
) -> User:
    owner.display_name = update.display_name
    await db.commit()
    return owner
