"""
API routes for User authentication & profile management (/api/v1/auth & /api/v1/users).
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.dependencies import get_current_user, get_db

router = APIRouter(tags=["Authentication & Users"])


class UserProfileUpdate(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=150)
    organization: str | None = Field(default=None, max_length=100)
    razorpay_key_id: str | None = Field(default=None, max_length=100)


class UserProfileResponse(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str
    organization: str | None = None
    created_at: str

    model_config = {"from_attributes": True}


class SessionInitRequest(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=150)
    organization: str | None = Field(default=None, max_length=100)



@router.post("/api/v1/auth/session", response_model=UserProfileResponse)
async def init_or_get_session(
    session_in: SessionInitRequest,
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Register or log in a user by email and return their session profile."""
    stmt = select(User).where(User.email == session_in.email)
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()

    if not user:
        user = User(
            id=uuid.uuid4(),
            email=session_in.email,
            display_name=session_in.display_name,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
    else:
        if user.display_name != session_in.display_name:
            user.display_name = session_in.display_name
            await db.commit()
            await db.refresh(user)

    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "organization": session_in.organization,
        "created_at": user.created_at.isoformat() if hasattr(user, "created_at") and user.created_at else "",
    }


@router.get("/api/v1/users/me", response_model=UserProfileResponse)
async def get_my_profile(
    current_user: User = Depends(get_current_user),
) -> Any:
    """Fetch current authenticated user profile."""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "display_name": current_user.display_name,
        "organization": getattr(current_user, "organization", "Enterprise FinOps"),
        "created_at": current_user.created_at.isoformat() if hasattr(current_user, "created_at") and current_user.created_at else "",
    }
