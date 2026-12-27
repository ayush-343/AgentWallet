"""
Pydantic schemas for checking the audit log.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AuditProblem(BaseModel):
    kind: Literal["ALTERED", "MISSING", "UNSIGNED"]
    sequence: int | None = Field(..., description="Which record, counting from 1")
    message: str


class AuditVerification(BaseModel):
    valid: bool
    count: int = Field(..., description="Records that checked out before the first problem")
    head_hash: str = Field(..., description="Hash of the newest record. Keep a copy elsewhere.")
    problem: AuditProblem | None
