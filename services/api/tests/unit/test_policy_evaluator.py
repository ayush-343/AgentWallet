"""
Unit tests for the pure Policy Engine evaluator.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.domain.enums import PolicyDecision, PolicyStatus, ReasonCode
from app.policy_engine import (
    EvaluationResult,
    LedgerSummarySnapshot,
    NormalizedProposal,
    PolicySnapshot,
    RuleTraceItem,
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
    merchant_purchases: int = 3,
    is_verified_merchant: bool = True,
    is_high_risk_category: bool = False,
    usual_price_paise: int | None = None,
    agent_reported_surge: bool = False,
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
        merchant_purchases=merchant_purchases,
        is_verified_merchant=is_verified_merchant,
        is_high_risk_category=is_high_risk_category,
        usual_price_paise=usual_price_paise,
        agent_reported_surge=agent_reported_surge,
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
    policy = make_policy(new_merchant_requires_approval=True, allowed_merchants=[])
    proposal = make_proposal(amount_paise=80000, merchant_purchases=0)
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


NOTHING_SPENT = LedgerSummarySnapshot(
    total_reserved_paise=0, total_captured_paise=0, daily_spent_paise=0
)


def decide(
    policy: PolicySnapshot,
    proposal: NormalizedProposal,
    ledger: LedgerSummarySnapshot = NOTHING_SPENT,
) -> EvaluationResult:
    return evaluate_policy(policy, proposal, ledger, datetime.now(UTC))


def rules(result: EvaluationResult) -> dict[str, RuleTraceItem]:
    return {rule.rule_name: rule for rule in result.rule_trace}


def test_an_approval_shows_every_rule_that_was_checked() -> None:
    """The trace used to list failures only, so an approval came with no evidence."""
    result = decide(make_policy(), make_proposal())
    assert set(rules(result)) == {
        "valid_amount",
        "policy_active",
        "policy_not_expired",
        "currency_match",
        "category_not_blocked",
        "category_allowed",
        "purpose_match",
        "merchant_allowed",
        "per_transaction_limit",
        "available_budget",
        "daily_limit",
        "auto_approval_threshold",
        "price_surge_protection",
        "new_merchant_check",
        "trust_score_check",
        "explicit_user_review",
    }
    assert all(rule.passed for rule in result.rule_trace)
    assert rules(result)["daily_limit"].details == {
        "amount_paise": 80000,
        "daily_remaining": 300000,
        "daily_limit": 300000,
    }


def test_a_denial_still_checks_the_remaining_rules() -> None:
    result = decide(make_policy(per_tx_limit=100000), make_proposal(amount_paise=250000))
    assert result.decision == PolicyDecision.DENY
    assert result.reason_codes == [ReasonCode.PER_TX_LIMIT_EXCEEDED]
    trace = rules(result)
    assert trace["category_allowed"].passed
    assert not trace["auto_approval_threshold"].passed
    assert trace["auto_approval_threshold"].decision == PolicyDecision.REQUIRE_APPROVAL


def test_a_merchant_outside_the_allowlist_is_denied() -> None:
    """The allowlist was saved and shown, but never enforced."""
    result = decide(make_policy(), make_proposal(merchant_id="unknown-shop"))
    assert result.decision == PolicyDecision.DENY
    assert result.reason_codes == [ReasonCode.MERCHANT_BLOCKED]


def test_an_empty_allowlist_allows_any_merchant() -> None:
    result = decide(make_policy(allowed_merchants=[]), make_proposal(merchant_id="unknown-shop"))
    assert rules(result)["merchant_allowed"].passed


def test_the_allowlist_ignores_case_and_spaces() -> None:
    result = decide(make_policy(allowed_merchants=[" Demo-Paper-Co "]), make_proposal())
    assert rules(result)["merchant_allowed"].passed


def test_two_rules_failing_for_one_reason_report_it_once() -> None:
    policy = make_policy(allowed_categories=["stationery"], blocked_categories=["office_supplies"])
    result = decide(policy, make_proposal())
    assert not rules(result)["category_not_blocked"].passed
    assert not rules(result)["category_allowed"].passed
    assert result.reason_codes == [ReasonCode.CATEGORY_BLOCKED]


# --- Trust and price, from history -----------------------------------------------------------


def trust_factors(result: EvaluationResult) -> dict[str, int]:
    return {f["reason"]: f["points"] for f in rules(result)["trust_score_check"].details["factors"]}


def test_a_merchant_we_have_paid_before_starts_at_full_trust() -> None:
    result = decide(make_policy(), make_proposal(merchant_purchases=1, usual_price_paise=80000))
    assert (result.trust_score, result.risk_score) == (100, 0)
    assert trust_factors(result) == {}


def test_the_first_purchase_from_an_approved_merchant_costs_a_little_trust() -> None:
    result = decide(make_policy(), make_proposal(merchant_purchases=0))
    assert result.trust_score == 90
    assert trust_factors(result) == {"First purchase from this approved merchant": -10}
    assert result.decision == PolicyDecision.APPROVE


def test_every_deduction_is_listed_and_the_score_stops_at_zero() -> None:
    result = decide(
        make_policy(allowed_merchants=[]),
        make_proposal(
            merchant_purchases=0,
            is_verified_merchant=False,
            is_high_risk_category=True,
            usual_price_paise=50000,
        ),
    )
    assert (result.trust_score, result.risk_score) == (0, 100)
    assert sorted(trust_factors(result).values()) == [-40, -25, -25, -20]


@pytest.mark.parametrize(("amount", "is_surge"), [(120000, False), (120001, True), (50000, False)])
def test_a_price_over_20_percent_above_usual_needs_a_human(amount: int, is_surge: bool) -> None:
    result = decide(make_policy(), make_proposal(amount_paise=amount, usual_price_paise=100000))
    assert rules(result)["price_surge_protection"].passed is not is_surge
    assert result.trust_score == (80 if is_surge else 100)
    expected = PolicyDecision.REQUIRE_APPROVAL if is_surge else PolicyDecision.APPROVE
    assert result.decision == expected


def test_an_agents_own_surge_warning_asks_a_human_but_is_not_evidence() -> None:
    result = decide(
        make_policy(), make_proposal(usual_price_paise=80000, agent_reported_surge=True)
    )
    assert result.reason_codes == [ReasonCode.SURGE_SPIKE_REVIEW]
    assert result.trust_score == 100


def test_without_price_history_there_is_nothing_to_compare() -> None:
    result = decide(make_policy(), make_proposal(usual_price_paise=None))
    assert rules(result)["price_surge_protection"].passed
    assert rules(result)["price_surge_protection"].details["usual_price_paise"] is None
