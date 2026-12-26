"""
API routes for Proposal inspection, human approval/rejection, checkout, and audit timeline.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.models import Approval, Proposal, User
from app.dependencies import (
    get_audit_service,
    get_current_user,
    get_db,
    get_ledger_service,
)
from app.domain.enums import (
    ActorType,
    AggregateType,
    ApprovalDecision,
    PolicyDecision,
    ProposalState,
    ReasonCode,
)
from app.ledger.service import InsufficientBudgetError, LedgerService
from app.payment.service import PaymentService, PaymentStateError
from app.policy_engine.explanations import explain_reason_code
from app.repositories.proposal_repo import ProposalRepository
from app.schemas.agent import (
    ApprovalActionRequest,
    ApprovalResponse,
    ApprovalSummary,
    AuditEventResponse,
    PolicyEvaluationSummary,
    ProposalDetailResponse,
)
from app.schemas.payment import CheckoutResponse

router = APIRouter(prefix="/api/v1/proposals", tags=["Proposals"])


@router.get("", response_model=list[ProposalDetailResponse])
async def list_proposals(
    limit: int = 20,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Sequence[ProposalDetailResponse]:
    """List recent procurement proposals for the authenticated user."""
    repo = ProposalRepository(db)
    proposals = await repo.list_by_user(current_user.id, limit=limit, offset=offset)

    responses = []
    for proposal in proposals:
        eval_summary: PolicyEvaluationSummary | None = None
        if proposal.evaluation:
            ev = proposal.evaluation
            rcs = [ReasonCode(rc) for rc in ev.reason_codes]
            explanations = [
                explain_reason_code(
                    rc,
                    {
                        "amount_paise": proposal.amount_paise,
                        "category": proposal.item_snapshot.get("category"),
                        "merchant_id": proposal.item_snapshot.get("merchant_id"),
                        "trust_score": ev.trust_score,
                    },
                )
                for rc in rcs
            ]
            eval_summary = PolicyEvaluationSummary(
                decision=PolicyDecision(ev.decision),
                reason_codes=rcs,
                explanations=explanations,
                risk_score=ev.risk_score,
                trust_score=ev.trust_score,
                created_at=ev.created_at,
            )

        approval_summary: ApprovalSummary | None = None
        if proposal.approval:
            ap = proposal.approval
            approval_summary = ApprovalSummary(
                decision=ApprovalDecision(ap.decision),
                reason=ap.reason,
                decided_at=ap.decided_at,
            )

        responses.append(
            ProposalDetailResponse(
                id=proposal.id,
                run_id=proposal.run_id,
                policy_id=proposal.policy_id,
                user_id=proposal.user_id,
                catalog_item_id=proposal.catalog_item_id,
                item_snapshot=proposal.item_snapshot,
                purpose_snapshot=proposal.purpose_snapshot,
                amount_paise=proposal.amount_paise,
                currency=proposal.currency,
                agent_rationale=proposal.agent_rationale,
                state=ProposalState(proposal.state),
                created_at=proposal.created_at,
                updated_at=proposal.updated_at,
                evaluation=eval_summary,
                approval=approval_summary,
            )
        )
    return responses


@router.get("/{proposal_id}", response_model=ProposalDetailResponse)
async def get_proposal(
    proposal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProposalDetailResponse:
    """Fetch proposal details, frozen snapshots, policy evaluation, and approval state."""
    repo = ProposalRepository(db)
    proposal = await repo.get_with_details(proposal_id, current_user.id)
    if not proposal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Proposal not found or not owned by user"},
        )

    eval_summary: PolicyEvaluationSummary | None = None
    if proposal.evaluation:
        ev = proposal.evaluation
        rcs = [ReasonCode(rc) for rc in ev.reason_codes]
        explanations = [
            explain_reason_code(
                rc,
                {
                    "amount_paise": proposal.amount_paise,
                    "category": proposal.item_snapshot.get("category"),
                    "merchant_id": proposal.item_snapshot.get("merchant_id"),
                    "trust_score": ev.trust_score,
                },
            )
            for rc in rcs
        ]
        eval_summary = PolicyEvaluationSummary(
            decision=PolicyDecision(ev.decision),
            reason_codes=rcs,
            explanations=explanations,
            risk_score=ev.risk_score,
            trust_score=ev.trust_score,
            created_at=ev.created_at,
        )

    approval_summary: ApprovalSummary | None = None
    if proposal.approval:
        ap = proposal.approval
        approval_summary = ApprovalSummary(
            decision=ApprovalDecision(ap.decision),
            reason=ap.reason,
            decided_at=ap.decided_at,
        )

    return ProposalDetailResponse(
        id=proposal.id,
        run_id=proposal.run_id,
        policy_id=proposal.policy_id,
        user_id=proposal.user_id,
        catalog_item_id=proposal.catalog_item_id,
        item_snapshot=proposal.item_snapshot,
        purpose_snapshot=proposal.purpose_snapshot,
        amount_paise=proposal.amount_paise,
        currency=proposal.currency,
        agent_rationale=proposal.agent_rationale,
        state=ProposalState(proposal.state),
        created_at=proposal.created_at,
        updated_at=proposal.updated_at,
        evaluation=eval_summary,
        approval=approval_summary,
    )


@router.post("/{proposal_id}/approve", response_model=ApprovalResponse)
async def approve_proposal(
    proposal_id: uuid.UUID,
    action: ApprovalActionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    ledger_service: LedgerService = Depends(get_ledger_service),
    audit_service: AuditService = Depends(get_audit_service),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
) -> ApprovalResponse:
    """Human approval for a proposal in PENDING_APPROVAL state."""
    correlation_id = x_request_id or getattr(request.state, "request_id", None)
    proposal = await db.get(Proposal, proposal_id)
    if not proposal or proposal.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Proposal not found or not owned by user"},
        )

    if proposal.state != ProposalState.PENDING_APPROVAL.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "INVALID_STATE",
                "message": f"Proposal cannot be approved in state '{proposal.state}'.",
            },
        )

    now = datetime.now(UTC)

    # 1. Record Approval with actor_user_id
    approval = Approval(
        proposal_id=proposal.id,
        actor_user_id=current_user.id,
        decision=ApprovalDecision.APPROVED,
        reason=action.reason or "Approved by user",
        decided_at=now,
    )
    db.add(approval)

    # 2. Update Proposal State
    proposal.state = ProposalState.APPROVED
    await db.flush()

    category = (
        proposal.item_snapshot.get("category") if isinstance(proposal.item_snapshot, dict) else None
    )
    # 3. Reserve Budget Atomically
    try:
        await ledger_service.reserve_budget(
            policy_id=proposal.policy_id,
            proposal_id=proposal.id,
            amount_paise=proposal.amount_paise,
            category=category,
            actor_type=ActorType.USER,
            actor_id=str(current_user.id),
            correlation_id=correlation_id,
        )
    except InsufficientBudgetError as err:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INSUFFICIENT_BUDGET", "message": str(err)},
        ) from err

    # 4. Audit Log
    await audit_service.log_event(
        aggregate_type=AggregateType.APPROVAL,
        aggregate_id=str(approval.id),
        event_type="PROPOSAL_APPROVED",
        actor_type=ActorType.USER,
        actor_id=str(current_user.id),
        correlation_id=correlation_id,
        payload={
            "proposal_id": str(proposal.id),
            "amount_paise": proposal.amount_paise,
            "decision": ApprovalDecision.APPROVED,
            "reason": approval.reason,
        },
    )

    await db.commit()

    return ApprovalResponse(
        proposal_id=proposal.id,
        decision=ApprovalDecision.APPROVED,
        state=ProposalState.APPROVED,
        reason=approval.reason,
        decided_at=now,
    )


@router.post("/{proposal_id}/reject", response_model=ApprovalResponse)
async def reject_proposal(
    proposal_id: uuid.UUID,
    action: ApprovalActionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    ledger_service: LedgerService = Depends(get_ledger_service),
    audit_service: AuditService = Depends(get_audit_service),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
) -> ApprovalResponse:
    """Human rejection for a proposal in PENDING_APPROVAL state."""
    correlation_id = x_request_id or getattr(request.state, "request_id", None)
    proposal = await db.get(Proposal, proposal_id)
    if not proposal or proposal.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Proposal not found or not owned by user"},
        )

    if proposal.state != ProposalState.PENDING_APPROVAL.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "INVALID_STATE",
                "message": f"Proposal cannot be rejected in state '{proposal.state}'.",
            },
        )

    now = datetime.now(UTC)

    # 1. Record Approval record with actor_user_id
    approval = Approval(
        proposal_id=proposal.id,
        actor_user_id=current_user.id,
        decision=ApprovalDecision.REJECTED,
        reason=action.reason or "Rejected by user",
        decided_at=now,
    )
    db.add(approval)

    # 2. Update Proposal State
    proposal.state = ProposalState.REJECTED
    await db.flush()

    # 3. Release Reservation if any was made
    await ledger_service.release_reservation(
        proposal_id=proposal.id,
        reason=approval.reason or "Rejected by user",
        actor_type=ActorType.USER,
        actor_id=str(current_user.id),
        correlation_id=correlation_id,
    )

    # 4. Audit Log
    await audit_service.log_event(
        aggregate_type=AggregateType.APPROVAL,
        aggregate_id=str(approval.id),
        event_type="PROPOSAL_REJECTED",
        actor_type=ActorType.USER,
        actor_id=str(current_user.id),
        correlation_id=correlation_id,
        payload={
            "proposal_id": str(proposal.id),
            "decision": ApprovalDecision.REJECTED,
            "reason": approval.reason,
        },
    )

    await db.commit()

    return ApprovalResponse(
        proposal_id=proposal.id,
        decision=ApprovalDecision.REJECTED,
        state=ProposalState.REJECTED,
        reason=approval.reason,
        decided_at=now,
    )


@router.post("/{proposal_id}/checkout", response_model=CheckoutResponse)
async def create_proposal_checkout(
    proposal_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> CheckoutResponse:
    """Create or reuse a Razorpay Test Mode checkout order for an approved proposal."""
    correlation_id = x_request_id or getattr(request.state, "request_id", None)
    payment_service = PaymentService(db)

    try:
        session = await payment_service.create_checkout(
            proposal_id=proposal_id,
            user_id=current_user.id,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
        )
        await db.commit()
        return CheckoutResponse(
            proposal_id=session.proposal_id,
            order_id=session.order_id,
            amount_paise=session.amount_paise,
            currency=session.currency,
            key_id=session.key_id,
            receipt=session.receipt,
            item_name=session.item_name,
            notes=session.notes,
        )
    except PaymentStateError as err:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE", "message": str(err)},
        ) from err
    except ValueError as err:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(err)},
        ) from err


@router.get("/{proposal_id}/audit", response_model=list[AuditEventResponse])
async def get_proposal_audit_timeline(
    proposal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    audit_service: AuditService = Depends(get_audit_service),
) -> Sequence[AuditEventResponse]:
    """Get the full chronological audit timeline for a proposal."""
    proposal = await db.get(Proposal, proposal_id)
    if not proposal or proposal.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Proposal not found or not owned by user"},
        )

    events = await audit_service.get_timeline(str(proposal_id))
    return [AuditEventResponse.model_validate(e) for e in events]
