"""
Pure, deterministic Policy Engine evaluator.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.domain.enums import PolicyDecision, PolicyStatus, ReasonCode
from app.policy_engine.models import (
    EvaluationResult,
    LedgerSummarySnapshot,
    NormalizedProposal,
    PolicySnapshot,
    RuleTraceItem,
)

SURGE_PERCENT = 20


def _trust_factors(
    proposal: NormalizedProposal, is_approved_merchant: bool, is_surge: bool
) -> list[dict[str, Any]]:
    """Every reason to trust this purchase less, and what each one costs out of 100."""
    first_purchase = proposal.merchant_purchases == 0
    factors = [
        (first_purchase and is_approved_merchant, "First purchase from this approved merchant", 10),
        (first_purchase and not is_approved_merchant, "New merchant", 25),
        (not proposal.is_verified_merchant, "Merchant is not verified", 25),
        (proposal.is_high_risk_category, "High-risk category", 40),
        (is_surge, f"Price is over {SURGE_PERCENT}% above usual", 20),
    ]
    return [{"reason": reason, "points": -cost} for applies, reason, cost in factors if applies]


def _purpose_matches(policy: PolicySnapshot, proposal: NormalizedProposal, category: str) -> bool:
    """True if the purchase and the policy share a word, or the policy lists the category."""
    if not policy.purpose or category in _normalize(policy.allowed_categories):
        return True
    allowed, wanted = policy.purpose.lower().strip(), proposal.purpose.lower().strip()
    words = set(f"{wanted} {category}".replace("_", " ").split())
    return (
        bool(words & set(allowed.replace("_", " ").split()))
        or allowed in wanted
        or wanted in allowed
        or category in allowed
    )


def _normalize(values: list[str]) -> list[str]:
    return [value.lower().strip() for value in values]


def evaluate_policy(
    policy: PolicySnapshot,
    proposal: NormalizedProposal,
    ledger: LedgerSummarySnapshot,
    evaluation_time: datetime,
) -> EvaluationResult:
    """
    Check a purchase against every rule. No I/O, so the same input always decides the same way.
    One failed DENY rule denies it. Otherwise one failed REQUIRE_APPROVAL rule sends it to a human.
    """
    trace: list[RuleTraceItem] = []

    def check(
        rule: str, passed: bool, otherwise: PolicyDecision, reason: ReasonCode, **details: Any
    ) -> None:
        trace.append(
            RuleTraceItem(
                rule_name=rule,
                passed=passed,
                decision=PolicyDecision.APPROVE if passed else otherwise,
                reason_code=None if passed else reason,
                details=details,
            )
        )

    deny, review = PolicyDecision.DENY, PolicyDecision.REQUIRE_APPROVAL
    amount = proposal.amount_paise
    category = proposal.category.lower().strip()

    # The request and the policy are usable
    check("valid_amount", amount > 0, deny, ReasonCode.MALFORMED_INPUT, amount_paise=amount)
    check(
        "policy_active",
        policy.status == PolicyStatus.ACTIVE,
        deny,
        ReasonCode.POLICY_INACTIVE,
        status=policy.status.value,
    )
    check(
        "policy_not_expired",
        policy.expires_at is None or evaluation_time <= policy.expires_at,
        deny,
        ReasonCode.POLICY_EXPIRED,
        expires_at=policy.expires_at.isoformat() if policy.expires_at else None,
    )
    check(
        "currency_match",
        proposal.currency.upper() == policy.currency.upper(),
        deny,
        ReasonCode.CURRENCY_MISMATCH,
        proposal_currency=proposal.currency,
        policy_currency=policy.currency,
    )

    # What this agent's key may do. Skipped when a person makes the request.
    if proposal.agent_allowed_categories:
        check(
            "agent_key_category_scope",
            category in _normalize(proposal.agent_allowed_categories),
            deny,
            ReasonCode.AGENT_KEY_CATEGORY_UNAUTHORIZED,
            category=proposal.category,
            allowed_by_agent_key=proposal.agent_allowed_categories,
        )
    if proposal.agent_max_tx_amount_paise is not None:
        check(
            "agent_key_per_tx_cap",
            amount <= proposal.agent_max_tx_amount_paise,
            deny,
            ReasonCode.PER_TX_LIMIT_EXCEEDED,
            amount_paise=amount,
            per_tx_limit=proposal.agent_max_tx_amount_paise,
            limit_of="this agent key",
        )

    # What may be bought, and from whom
    is_listed = proposal.merchant_id.lower().strip() in _normalize(policy.allowed_merchant_ids)
    check(
        "category_not_blocked",
        category not in _normalize(policy.blocked_categories),
        deny,
        ReasonCode.CATEGORY_BLOCKED,
        category=proposal.category,
        blocked=policy.blocked_categories,
    )
    check(
        "category_allowed",
        not policy.allowed_categories or category in _normalize(policy.allowed_categories),
        deny,
        ReasonCode.CATEGORY_BLOCKED,
        category=proposal.category,
        allowed=policy.allowed_categories,
    )
    check(
        "purpose_match",
        _purpose_matches(policy, proposal, category),
        deny,
        ReasonCode.PURPOSE_MISMATCH,
        proposal_purpose=proposal.purpose,
        policy_purpose=policy.purpose,
    )
    check(
        "merchant_allowed",
        is_listed or not policy.allowed_merchant_ids,
        deny,
        ReasonCode.MERCHANT_BLOCKED,
        merchant_id=proposal.merchant_id,
        merchant_name=proposal.merchant_name,
        allowed=policy.allowed_merchant_ids,
    )

    # Whether the money is there
    envelope = next(
        (
            envelope
            for envelope in policy.envelopes
            if envelope.is_active and envelope.category_code.lower().strip() == category
        ),
        None,
    )
    if envelope:
        check(
            "category_envelope_per_tx_limit",
            amount <= envelope.per_tx_limit_paise,
            deny,
            ReasonCode.PER_TX_LIMIT_EXCEEDED,
            amount_paise=amount,
            per_tx_limit=envelope.per_tx_limit_paise,
            limit_of=f"the '{envelope.name}' envelope",
        )
        committed = ledger.get_category_committed_paise(envelope.category_code)
        check(
            "category_envelope_budget",
            amount <= envelope.allocated_paise - committed,
            deny,
            ReasonCode.EXCEEDS_CATEGORY_ENVELOPE,
            amount_paise=amount,
            envelope=envelope.name,
            envelope_remaining=envelope.allocated_paise - committed,
            envelope_allocated=envelope.allocated_paise,
        )
    check(
        "per_transaction_limit",
        amount <= policy.per_transaction_limit_paise,
        deny,
        ReasonCode.PER_TX_LIMIT_EXCEEDED,
        amount_paise=amount,
        per_tx_limit=policy.per_transaction_limit_paise,
        limit_of="this policy",
    )
    available = policy.total_limit_paise - ledger.total_committed_paise
    check(
        "available_budget",
        amount <= available,
        deny,
        ReasonCode.INSUFFICIENT_AVAILABLE_BUDGET,
        amount_paise=amount,
        available_budget=available,
        total_limit=policy.total_limit_paise,
    )
    daily_remaining = policy.daily_limit_paise - ledger.daily_spent_paise
    check(
        "daily_limit",
        amount <= daily_remaining,
        deny,
        ReasonCode.DAILY_LIMIT_EXCEEDED,
        amount_paise=amount,
        daily_remaining=daily_remaining,
        daily_limit=policy.daily_limit_paise,
    )

    # Whether a human should look first
    threshold = policy.approval_threshold_paise
    if envelope and envelope.auto_approve_threshold_paise > 0:
        threshold = min(threshold, envelope.auto_approve_threshold_paise)
    check(
        "auto_approval_threshold",
        amount <= threshold,
        review,
        ReasonCode.AMOUNT_THRESHOLD_REVIEW,
        amount_paise=amount,
        threshold_paise=threshold,
    )
    usual = proposal.usual_price_paise
    is_surge = usual is not None and amount * 100 > usual * (100 + SURGE_PERCENT)
    check(
        "price_surge_protection",
        not is_surge and not proposal.agent_reported_surge,
        review,
        ReasonCode.SURGE_SPIKE_REVIEW,
        amount_paise=amount,
        usual_price_paise=usual,
        percent_above_usual=round(amount * 100 / usual) - 100 if usual else None,
        reported_by_agent=proposal.agent_reported_surge,
    )
    is_new = proposal.merchant_purchases == 0 and not is_listed
    check(
        "new_merchant_check",
        not (is_new and policy.new_merchant_requires_approval),
        review,
        ReasonCode.NEW_MERCHANT_REVIEW,
        merchant_id=proposal.merchant_id,
        merchant_name=proposal.merchant_name,
        past_purchases=proposal.merchant_purchases,
    )
    factors = _trust_factors(proposal, is_listed, is_surge)
    trust_score = max(0, 100 + sum(factor["points"] for factor in factors))
    check(
        "trust_score_check",
        trust_score >= policy.min_trust_score_auto_approve,
        review,
        ReasonCode.LOW_TRUST_REVIEW,
        trust_score=trust_score,
        min_required=policy.min_trust_score_auto_approve,
        factors=factors,
    )
    check(
        "explicit_user_review",
        not proposal.user_requested_review,
        review,
        ReasonCode.USER_REQUESTED_REVIEW,
    )

    outcomes = {rule.decision for rule in trace}
    decision = next((d for d in (deny, review) if d in outcomes), PolicyDecision.APPROVE)
    reasons = [r.reason_code for r in trace if r.reason_code and r.decision == decision]
    return EvaluationResult(
        decision=decision,
        reason_codes=list(dict.fromkeys(reasons)) or [ReasonCode.WITHIN_POLICY],
        risk_score=100 - trust_score,
        trust_score=trust_score,
        rule_trace=trace,
        input_snapshot={
            "policy_id": str(policy.id),
            "policy_version": policy.version,
            "proposal_id": str(proposal.proposal_id),
            "amount_paise": amount,
            "category": proposal.category,
            "merchant_id": proposal.merchant_id,
        },
    )
