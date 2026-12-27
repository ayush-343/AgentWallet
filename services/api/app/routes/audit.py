"""
API route for checking the audit log (/api/v1/audit).
"""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.models import User
from app.dependencies import get_db, get_owner
from app.schemas.audit import AuditVerification

router = APIRouter(prefix="/api/v1/audit", tags=["Audit"])


@router.get("/verify", response_model=AuditVerification)
async def verify_audit_log(
    current_user: User = Depends(get_owner), db: AsyncSession = Depends(get_db)
) -> AuditVerification:
    """Recompute the hash of every record and report the first one that does not match."""
    return AuditVerification(**asdict(await AuditService(db).verify(current_user.id)))
