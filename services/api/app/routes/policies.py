"""
API routes for Policy management (/api/v1/policies).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, status

from app.db.models import User
from app.dependencies import DEMO_USER_ID, get_current_user, get_ledger_service, get_policy_service
from app.ledger.service import BudgetState, LedgerService
from app.schemas.policy import PolicyCreate, PolicyResponse
from app.services.policy_service import PolicyService

router = APIRouter(prefix="/api/v1/policies", tags=["Policies"])


@router.post("", response_model=PolicyResponse, status_code=status.HTTP_201_CREATED)
async def create_policy(
    policy_in: PolicyCreate,
    current_user: User = Depends(get_current_user),
    policy_service: PolicyService = Depends(get_policy_service),
) -> PolicyResponse:
    """Create a new version of a budget policy."""
    policy = await policy_service.create_policy(current_user.id, policy_in)
    await policy_service.session.commit()
    loaded_policy = await policy_service.get_by_id(policy.id, current_user.id)
    return PolicyResponse.model_validate(loaded_policy or policy)


@router.get("", response_model=list[PolicyResponse])
async def list_policies(
    current_user: User = Depends(get_current_user),
    policy_service: PolicyService = Depends(get_policy_service),
) -> Sequence[PolicyResponse]:
    """List all versioned policies for the authenticated user."""
    policies = await policy_service.list_policies(current_user.id)
    if not policies and current_user.id != DEMO_USER_ID:
        policies = await policy_service.list_policies(DEMO_USER_ID)
    return [PolicyResponse.model_validate(p) for p in policies]


@router.get("/active", response_model=PolicyResponse)
async def get_active_policy(
    current_user: User = Depends(get_current_user),
    policy_service: PolicyService = Depends(get_policy_service),
) -> PolicyResponse:
    """Get the currently active policy for the authenticated user."""
    policy = await policy_service.get_active_policy(current_user.id)
    if not policy and current_user.id != DEMO_USER_ID:
        policy = await policy_service.get_active_policy(DEMO_USER_ID)
    if not policy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "No active policy found for user"},
        )
    return PolicyResponse.model_validate(policy)


@router.get("/{policy_id}", response_model=PolicyResponse)
async def get_policy_by_id(
    policy_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    policy_service: PolicyService = Depends(get_policy_service),
) -> PolicyResponse:
    """Get a specific policy version by ID."""
    policy = await policy_service.get_by_id(policy_id, current_user.id)
    if not policy and current_user.id != DEMO_USER_ID:
        policy = await policy_service.get_by_id(policy_id, DEMO_USER_ID)
    if not policy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Policy not found or not owned by user"},
        )
    return PolicyResponse.model_validate(policy)


@router.get("/{policy_id}/budget", response_model=BudgetState)
async def get_policy_budget(
    policy_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    policy_service: PolicyService = Depends(get_policy_service),
    ledger_service: LedgerService = Depends(get_ledger_service),
) -> BudgetState:
    """Get detailed derived budget balances (total, available, reserved, captured, daily, envelopes)."""
    policy = await policy_service.get_by_id(policy_id, current_user.id)
    if not policy and current_user.id != DEMO_USER_ID:
        policy = await policy_service.get_by_id(policy_id, DEMO_USER_ID)
    if not policy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Policy not found or not owned by user"},
        )
    return await ledger_service.get_budget_state(policy.id)


@router.post("/{policy_id}/activate", response_model=PolicyResponse)
async def activate_policy(
    policy_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    policy_service: PolicyService = Depends(get_policy_service),
) -> PolicyResponse:
    """Activate a policy version, archiving previously active versions."""
    try:
        policy = await policy_service.activate_policy(policy_id, current_user.id)
        await policy_service.session.commit()
        loaded_policy = await policy_service.get_by_id(policy.id, current_user.id)
        return PolicyResponse.model_validate(loaded_policy or policy)
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(err)},
        ) from err

