"""
Unit tests for the pure Policy Engine evaluator.
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.domain.enums import PolicyDecision, PolicyStatus, ReasonCode
from app.policy_engine import (
    LedgerSummarySnapshot,
    NormalizedProposal,
    PolicySnapshot,
    compute_trust_and_risk,
    evaluate_policy,
)


def make_policy(
    total_limit: int = 500000,
    daily_limit: int = 300000,
    per_tx_limit: int = 200000,
    approval_threshold: int = 200000,
    status: PolicyStatus = PolicyStatus.ACTIVE,
    expires_at: datetime | None = None,
    allowed_categories: list[str] | None = None,
    blocked_categories: list[str] | None = None,
    allowed_merchants: list[str] | None = None,
    new_merchant_requires_approval: bool = True,
    min_trust_score: int = 70,
    purpose: str = "office supplies",
) -> PolicySnapshot:
    return PolicySnapshot(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Office Supplies Policy",
        version=1,
        status=status,
        purpose=purpose,
        currency="INR",
        total_limit_paise=total_limit,
        daily_limit_paise=daily_limit,
        per_transaction_limit_paise=per_tx_limit,
        approval_threshold_paise=approval_threshold,
        allowed_categories=allowed_categories
        if allowed_categories is not None
        else ["office_supplies", "stationery"],
        blocked_categories=blocked_categories
        if blocked_categories is not None
        else ["gambling", "crypto"],
        allowed_merchant_ids=allowed_merchants
        if allowed_merchants is not None
        else ["demo-paper-co"],
        new_merchant_requires_approval=new_merchant_requires_approval,
        min_trust_score_auto_approve=min_trust_score,
        expires_at=expires_at,
    )


def make_proposal(
    amount_paise: int = 80000,
    category: str = "office_supplies",
    merchant_id: str = "demo-paper-co",
    currency: str = "INR",
    purpose: str = "office supplies",
    is_new_merchant: bool = False,
    is_verified_merchant: bool = True,
    is_high_risk_category: bool = False,
    is_price_outlier: bool = False,
    user_requested_review: bool = False,
) -> NormalizedProposal:
    return NormalizedProposal(
        proposal_id=uuid.uuid4(),
        catalog_item_id="paper-a4",
        item_name="A4 Copier Paper",
        category=category,
        merchant_id=merchant_id,
        merchant_name="Demo Paper Co",
        amount_paise=amount_paise,
        currency=currency,
        purpose=purpose,
        agent_rationale="Matches request for office supplies",
        is_new_merchant=is_new_merchant,
        is_verified_merchant=is_verified_merchant,
        is_high_risk_category=is_high_risk_category,
        is_price_outlier=is_price_outlier,
        user_requested_review=user_requested_review,
    )


def test_auto_approval_for_compliant_proposal() -> None:
    policy = make_policy()
    proposal = make_proposal(amount_paise=80000)
    ledger = LedgerSummarySnapshot(
        total_reserved_paise=0, total_captured_paise=0, daily_spent_paise=0
    )
    now = datetime.now(UTC)

    result = evaluate_policy(policy, proposal, ledger, now)
    assert result.decision == PolicyDecision.APPROVE
    assert result.reason_codes == [ReasonCode.WITHIN_POLICY]
    assert result.trust_score == 100
    assert result.risk_score == 0


def test_requires_approval_when_exceeding_threshold() -> None:
    # Set total, daily, and per_tx limits to 500000 so ₹4,500 is within limits but above threshold
    policy = make_policy(
        total_limit=500000,
        daily_limit=500000,
        per_tx_limit=500000,
        approval_threshold=200000,
    )
    proposal = make_proposal(amount_paise=450000)  # ₹4,500 > ₹2,000 threshold
    ledger = LedgerSummarySnapshot(
        total_reserved_paise=0, total_captured_paise=0, daily_spent_paise=0
    )
    now = datetime.now(UTC)

    result = evaluate_policy(policy, proposal, ledger, now)
    assert result.decision == PolicyDecision.REQUIRE_APPROVAL
    assert ReasonCode.AMOUNT_THRESHOLD_REVIEW in result.reason_codes


def test_requires_approval_for_new_merchant() -> None:
    policy = make_policy(new_merchant_requires_approval=True)
    proposal = make_proposal(amount_paise=80000, is_new_merchant=True)
    ledger = LedgerSummarySnapshot(
        total_reserved_paise=0, total_captured_paise=0, daily_spent_paise=0
    )
    now = datetime.now(UTC)

    result = evaluate_policy(policy, proposal, ledger, now)
    assert result.decision == PolicyDecision.REQUIRE_APPROVAL
    assert ReasonCode.NEW_MERCHANT_REVIEW in result.reason_codes
    assert result.trust_score == 75  # 100 - 25


def test_deny_blocked_category() -> None:
    policy = make_policy()
    proposal = make_proposal(category="gambling")
    ledger = LedgerSummarySnapshot(
        total_reserved_paise=0, total_captured_paise=0, daily_spent_paise=0
    )
    now = datetime.now(UTC)

    result = evaluate_policy(policy, proposal, ledger, now)
    assert result.decision == PolicyDecision.DENY
    assert ReasonCode.CATEGORY_BLOCKED in result.reason_codes


def test_deny_per_tx_limit_exceeded() -> None:
    policy = make_policy(per_tx_limit=200000)
    proposal = make_proposal(amount_paise=250000)
    ledger = LedgerSummarySnapshot(
        total_reserved_paise=0, total_captured_paise=0, daily_spent_paise=0
    )
    now = datetime.now(UTC)

    result = evaluate_policy(policy, proposal, ledger, now)
    assert result.decision == PolicyDecision.DENY
    assert ReasonCode.PER_TX_LIMIT_EXCEEDED in result.reason_codes


def test_deny_insufficient_available_budget() -> None:
    policy = make_policy(total_limit=500000)
    # Total limit 500000, 450000 already committed -> 50000 available
    ledger = LedgerSummarySnapshot(
        total_reserved_paise=200000,
        total_captured_paise=250000,
        daily_spent_paise=250000,
    )
    proposal = make_proposal(amount_paise=80000)  # Needs 80000, only 50000 available
    now = datetime.now(UTC)

    result = evaluate_policy(policy, proposal, ledger, now)
    assert result.decision == PolicyDecision.DENY
    assert ReasonCode.INSUFFICIENT_AVAILABLE_BUDGET in result.reason_codes


def test_deny_expired_policy() -> None:
    past = datetime.now(UTC) - timedelta(days=1)
    policy = make_policy(expires_at=past)
    proposal = make_proposal()
    ledger = LedgerSummarySnapshot(
        total_reserved_paise=0, total_captured_paise=0, daily_spent_paise=0
    )
    now = datetime.now(UTC)

    result = evaluate_policy(policy, proposal, ledger, now)
    assert result.decision == PolicyDecision.DENY
    assert ReasonCode.POLICY_EXPIRED in result.reason_codes


def test_deny_currency_mismatch() -> None:
    policy = make_policy()
    proposal = make_proposal(currency="USD")
    ledger = LedgerSummarySnapshot(
        total_reserved_paise=0, total_captured_paise=0, daily_spent_paise=0
    )
    now = datetime.now(UTC)

    result = evaluate_policy(policy, proposal, ledger, now)
    assert result.decision == PolicyDecision.DENY
    assert ReasonCode.CURRENCY_MISMATCH in result.reason_codes


def test_trust_formula_deductions() -> None:
    proposal = make_proposal(
        is_new_merchant=True,  # -25
        is_verified_merchant=False,  # -25
        is_high_risk_category=True,  # -40
        is_price_outlier=True,  # -20
    )
    trust, risk = compute_trust_and_risk(proposal)
    # 100 - 25 - 25 - 40 - 20 = -10, clamped to 0
    assert trust == 0
    assert risk == 100
