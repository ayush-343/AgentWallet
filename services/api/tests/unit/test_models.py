"""
Unit tests for database models, enums, and entity constraints.
"""

import uuid

from app.db.models import (
    Approval,
    AuditEvent,
    BudgetLedgerEntry,
    CatalogItem,
    PaymentAttempt,
    Policy,
    PolicyEvaluation,
    Proposal,
    User,
    WebhookEvent,
)
from app.domain.enums import (
    ActorType,
    AggregateType,
    ApprovalDecision,
    LedgerEntryStatus,
    LedgerKind,
    PaymentAttemptStatus,
    PolicyDecision,
    PolicyStatus,
    ProposalState,
    ReasonCode,
)


def test_model_instantiation() -> None:
    user_id = uuid.uuid4()
    user = User(id=user_id, email="test@example.com", display_name="Test User")
    assert user.email == "test@example.com"
    assert user.id == user_id

    policy = Policy(
        user_id=user_id,
        name="Test Policy",
        version=1,
        status=PolicyStatus.ACTIVE,
        purpose="office supplies",
        currency="INR",
        total_limit_paise=500000,
        daily_limit_paise=300000,
        per_transaction_limit_paise=200000,
        approval_threshold_paise=200000,
        allowed_categories=["office_supplies"],
        blocked_categories=["gambling"],
        allowed_merchant_ids=["demo-merchant"],
        new_merchant_requires_approval=True,
        min_trust_score_auto_approve=70,
        rule_snapshot={},
    )
    assert policy.total_limit_paise == 500000
    assert policy.status == "ACTIVE"

    catalog_item = CatalogItem(
        id="paper-a4",
        merchant_id="merchant-1",
        merchant_name="Merchant 1",
        name="A4 Paper",
        category="office_supplies",
        amount_paise=80000,
        currency="INR",
        trust_inputs={"is_new_merchant": False},
    )
    assert catalog_item.amount_paise == 80000

    proposal = Proposal(
        run_id=uuid.uuid4(),
        policy_id=policy.id,
        user_id=user_id,
        catalog_item_id=catalog_item.id,
        item_snapshot={"name": "A4 Paper"},
        purpose_snapshot="office supplies",
        amount_paise=80000,
        currency="INR",
        agent_rationale="Matches request for paper",
        state=ProposalState.SUBMITTED,
    )
    assert proposal.state == "SUBMITTED"

    evaluation = PolicyEvaluation(
        proposal_id=proposal.id,
        policy_id=policy.id,
        policy_version=1,
        decision=PolicyDecision.APPROVE,
        reason_codes=[ReasonCode.WITHIN_POLICY],
        risk_score=0,
        trust_score=100,
        input_snapshot={},
        rule_trace=[],
    )
    assert evaluation.decision == "APPROVE"

    ledger_entry = BudgetLedgerEntry(
        policy_id=policy.id,
        proposal_id=proposal.id,
        kind=LedgerKind.RESERVE,
        amount_paise=80000,
        effective_date=policy.created_at.date() if policy.created_at else None,
        status=LedgerEntryStatus.ACTIVE,
    )
    assert ledger_entry.kind == "RESERVE"

    approval = Approval(
        proposal_id=proposal.id,
        actor_user_id=user_id,
        decision=ApprovalDecision.APPROVED,
        reason="Looks good",
    )
    assert approval.decision == "APPROVED"

    payment_attempt = PaymentAttempt(
        proposal_id=proposal.id,
        provider="razorpay",
        provider_order_id="order_12345",
        status=PaymentAttemptStatus.CREATED,
        amount_paise=80000,
        currency="INR",
        receipt=f"rcpt_{proposal.id}",
    )
    assert payment_attempt.provider == "razorpay"

    webhook = WebhookEvent(
        provider_event_id="evt_12345",
        event_type="payment.captured",
        payload_hash="abc123hash",
        payload={"id": "evt_12345"},
        status="RECEIVED",
    )
    assert webhook.provider_event_id == "evt_12345"

    audit = AuditEvent(
        aggregate_type=AggregateType.PROPOSAL,
        aggregate_id=str(proposal.id),
        event_type="PROPOSAL_CREATED",
        actor_type=ActorType.AGENT,
        payload={"amount_paise": 80000},
    )
    assert audit.aggregate_type == "PROPOSAL"
