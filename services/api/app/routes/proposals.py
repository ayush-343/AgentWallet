"""
API routes for Proposal inspection, human approval/rejection, checkout, and audit timeline.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.models import Approval, Proposal, User
from app.dependencies import (
    Caller,
    get_audit_service,
    get_caller,
    get_db,
    get_ledger_service,
    get_owner,
)
from app.domain.enums import (
    ActorType,
    AggregateType,
    ApprovalDecision,
    PaymentAttemptStatus,
    PolicyDecision,
    ProposalState,
    ReasonCode,
)
from app.ledger.service import InsufficientBudgetError, LedgerService
from app.payment.adapter import PaymentProviderError
from app.payment.service import Actor, PaymentService, PaymentStateError
from app.policy_engine.explanations import explain_decision
from app.repositories.proposal_repo import ProposalRepository
from app.repositories.wallet_repo import lock_wallet
from app.schemas.agent import (
    ApprovalActionRequest,
    ApprovalResponse,
    ApprovalSummary,
    AuditEventResponse,
    PolicyEvaluationSummary,
    ProposalDetailResponse,
)
from app.schemas.payment import CheckoutResponse, PaymentSummary, SimulatePaymentRequest

router = APIRouter(prefix="/api/v1/proposals", tags=["Proposals"])


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "NOT_FOUND", "message": "Proposal not found"},
    )


def _conflict(code: str, err: Exception) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT, detail={"code": code, "message": str(err)}
    )


def _to_response(proposal: Proposal) -> ProposalDetailResponse:
    evaluation = None
    if ev := proposal.evaluation:
        decision = PolicyDecision(ev.decision)
        evaluation = PolicyEvaluationSummary(
            decision=decision,
            reason_codes=[ReasonCode(code) for code in ev.reason_codes],
            explanations=explain_decision(decision, ev.rule_trace),
            rule_trace=ev.rule_trace,
            risk_score=ev.risk_score,
            trust_score=ev.trust_score,
            created_at=ev.created_at,
        )
    approval = None
    if ap := proposal.approval:
        approval = ApprovalSummary(
            decision=ApprovalDecision(ap.decision), reason=ap.reason, decided_at=ap.decided_at
        )
    payment = None
    if attempts := proposal.payment_attempts:
        latest = max(attempts, key=lambda attempt: attempt.created_at)
        payment = PaymentSummary(
            order_id=latest.provider_order_id,
            payment_id=latest.provider_payment_id,
            status=PaymentAttemptStatus(latest.status),
            simulated=latest.provider == "simulated",
        )
    return ProposalDetailResponse(
        id=proposal.id,
        run_id=proposal.run_id,
        policy_id=proposal.policy_id,
        user_id=proposal.user_id,
        catalog_item_id=proposal.catalog_item_id,
        item_snapshot=proposal.item_snapshot,
        purpose_snapshot=proposal.purpose_snapshot,
        quantity=proposal.quantity,
        amount_paise=proposal.amount_paise,
        currency=proposal.currency,
        agent_rationale=proposal.agent_rationale,
        state=ProposalState(proposal.state),
        created_at=proposal.created_at,
        updated_at=proposal.updated_at,
        evaluation=evaluation,
        approval=approval,
        payment=payment,
    )


async def _get_visible(db: AsyncSession, caller: Caller, proposal_id: uuid.UUID) -> Proposal:
    """The owner sees every proposal in the wallet. An agent sees only the ones it made."""
    proposal = await ProposalRepository(db).get_with_details(
        proposal_id, caller.user.id, caller.agent_key.id if caller.agent_key else None
    )
    if not proposal:
        raise _not_found()
    return proposal


async def _lock_pending(
    db: AsyncSession, owner: User, proposal_id: uuid.UUID, action: str
) -> Proposal:
    """The proposal, if it still waits for a decision. Locked, so only one decision counts."""
    await lock_wallet(db, owner.id)
    proposal = await db.get(Proposal, proposal_id, populate_existing=True)
    if not proposal or proposal.user_id != owner.id:
        raise _not_found()
    if proposal.state != ProposalState.PENDING_APPROVAL:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "INVALID_STATE",
                "message": f"Proposal cannot be {action} in state '{proposal.state}'.",
            },
        )
    return proposal


@router.get("", response_model=list[ProposalDetailResponse])
async def list_proposals(
    limit: int = 20,
    offset: int = 0,
    caller: Caller = Depends(get_caller),
    db: AsyncSession = Depends(get_db),
) -> Sequence[ProposalDetailResponse]:
    """Recent proposals, newest first."""
    proposals = await ProposalRepository(db).list_by_user(
        caller.user.id,
        limit=limit,
        offset=offset,
        agent_key_id=caller.agent_key.id if caller.agent_key else None,
    )
    return [_to_response(proposal) for proposal in proposals]


@router.get("/{proposal_id}", response_model=ProposalDetailResponse)
async def get_proposal(
    proposal_id: uuid.UUID,
    caller: Caller = Depends(get_caller),
    db: AsyncSession = Depends(get_db),
) -> ProposalDetailResponse:
    """One proposal with its frozen item, policy decision and approval."""
    return _to_response(await _get_visible(db, caller, proposal_id))


@router.post("/{proposal_id}/approve", response_model=ApprovalResponse)
async def approve_proposal(
    proposal_id: uuid.UUID,
    action: ApprovalActionRequest,
    request: Request,
    current_user: User = Depends(get_owner),
    db: AsyncSession = Depends(get_db),
    ledger_service: LedgerService = Depends(get_ledger_service),
    audit_service: AuditService = Depends(get_audit_service),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
) -> ApprovalResponse:
    """Human approval for a proposal in PENDING_APPROVAL state."""
    correlation_id = x_request_id or getattr(request.state, "request_id", None)
    proposal = await _lock_pending(db, current_user, proposal_id, "approved")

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
        raise _conflict("INSUFFICIENT_BUDGET", err) from err

    # 4. Audit Log
    await audit_service.log_event(
        user_id=current_user.id,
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
    current_user: User = Depends(get_owner),
    db: AsyncSession = Depends(get_db),
    ledger_service: LedgerService = Depends(get_ledger_service),
    audit_service: AuditService = Depends(get_audit_service),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
) -> ApprovalResponse:
    """Human rejection for a proposal in PENDING_APPROVAL state."""
    correlation_id = x_request_id or getattr(request.state, "request_id", None)
    proposal = await _lock_pending(db, current_user, proposal_id, "rejected")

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
        user_id=current_user.id,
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
    caller: Caller = Depends(get_caller),
    db: AsyncSession = Depends(get_db),
) -> CheckoutResponse:
    """Open the payment for an approved purchase. Asking again returns the same order."""
    await _get_visible(db, caller, proposal_id)
    actor = (
        Actor(ActorType.AGENT, str(caller.agent_key.id))
        if caller.agent_key
        else Actor(ActorType.USER, str(caller.user.id))
    )
    try:
        session = await PaymentService(db).create_checkout(
            proposal_id=proposal_id,
            user_id=caller.user.id,
            actor=actor,
            correlation_id=request.state.request_id,
        )
    except PaymentStateError as err:
        raise _conflict("INVALID_STATE", err) from err
    except InsufficientBudgetError as err:
        raise _conflict("INSUFFICIENT_BUDGET", err) from err
    except PaymentProviderError as err:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": "PAYMENT_PROVIDER_ERROR", "message": str(err)},
        ) from err
    await db.commit()
    return CheckoutResponse(**asdict(session))


@router.post("/{proposal_id}/simulate-payment", response_model=ProposalDetailResponse)
async def simulate_payment(
    proposal_id: uuid.UUID,
    body: SimulatePaymentRequest,
    request: Request,
    current_user: User = Depends(get_owner),
    db: AsyncSession = Depends(get_db),
) -> ProposalDetailResponse:
    """Finish a checkout without Razorpay. Only works while no Razorpay keys are set."""
    caller = Caller(user=current_user)
    await _get_visible(db, caller, proposal_id)
    try:
        await PaymentService(db).simulate_payment(
            proposal_id=proposal_id,
            user_id=current_user.id,
            succeeds=body.outcome == "success",
            correlation_id=request.state.request_id,
        )
    except PaymentStateError as err:
        raise _conflict("INVALID_STATE", err) from err
    await db.commit()
    return _to_response(await _get_visible(db, caller, proposal_id))


@router.get("/{proposal_id}/audit", response_model=list[AuditEventResponse])
async def get_proposal_audit_timeline(
    proposal_id: uuid.UUID,
    current_user: User = Depends(get_owner),
    db: AsyncSession = Depends(get_db),
    audit_service: AuditService = Depends(get_audit_service),
) -> Sequence[AuditEventResponse]:
    """Get the full chronological audit timeline for a proposal."""
    proposal = await db.get(Proposal, proposal_id)
    if not proposal or proposal.user_id != current_user.id:
        raise _not_found()

    events = await audit_service.get_timeline(current_user.id, str(proposal_id))
    return [AuditEventResponse.model_validate(e) for e in events]
