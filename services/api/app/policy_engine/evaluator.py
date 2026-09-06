"""
Pure, deterministic Policy Engine evaluator.
"""

from __future__ import annotations

from datetime import datetime

from app.domain.enums import PolicyDecision, PolicyStatus, ReasonCode
from app.policy_engine.models import (
    EvaluationResult,
    LedgerSummarySnapshot,
    NormalizedProposal,
    PolicySnapshot,
    RuleTraceItem,
)


def compute_trust_and_risk(proposal: NormalizedProposal) -> tuple[int, int]:
    """Compute trust (0-100) and risk (0-100) from fixed catalog attributes."""
    trust = 100
    if proposal.is_new_merchant:
        trust -= 25
    if not proposal.is_verified_merchant:
        trust -= 25
    if proposal.is_high_risk_category:
        trust -= 40
    if proposal.is_price_outlier:
        trust -= 20

    trust_score = max(0, min(100, trust))
    risk_score = 100 - trust_score
    return trust_score, risk_score


def evaluate_policy(
    policy: PolicySnapshot,
    proposal: NormalizedProposal,
    ledger: LedgerSummarySnapshot,
    evaluation_time: datetime,
) -> EvaluationResult:
    """
    Pure deterministic policy evaluation.
    Evaluation order: Deny > Review > Approve.
    """
    rule_trace: list[RuleTraceItem] = []
    deny_reasons: list[ReasonCode] = []
    review_reasons: list[ReasonCode] = []

    # 1. Reject malformed / inactive / expired / currency mismatch
    if proposal.amount_paise <= 0:
        deny_reasons.append(ReasonCode.MALFORMED_INPUT)
        rule_trace.append(
            RuleTraceItem(
                rule_name="valid_amount",
                passed=False,
                decision=PolicyDecision.DENY,
                reason_code=ReasonCode.MALFORMED_INPUT,
                details={"amount_paise": proposal.amount_paise},
            )
        )

    if policy.status != PolicyStatus.ACTIVE:
        deny_reasons.append(ReasonCode.POLICY_INACTIVE)
        rule_trace.append(
            RuleTraceItem(
                rule_name="policy_active",
                passed=False,
                decision=PolicyDecision.DENY,
                reason_code=ReasonCode.POLICY_INACTIVE,
                details={"status": policy.status},
            )
        )

    if policy.expires_at:
        pol_exp = (
            policy.expires_at
            if policy.expires_at.tzinfo is not None
            else policy.expires_at.replace(tzinfo=datetime.now().astimezone().tzinfo)
        )
        eval_t = (
            evaluation_time
            if evaluation_time.tzinfo is not None
            else evaluation_time.replace(tzinfo=datetime.now().astimezone().tzinfo)
        )
        if eval_t > pol_exp:
            deny_reasons.append(ReasonCode.POLICY_EXPIRED)
            rule_trace.append(
                RuleTraceItem(
                    rule_name="policy_not_expired",
                    passed=False,
                    decision=PolicyDecision.DENY,
                    reason_code=ReasonCode.POLICY_EXPIRED,
                    details={"expires_at": policy.expires_at.isoformat()},
                )
            )

    if proposal.currency.upper() != policy.currency.upper():
        deny_reasons.append(ReasonCode.CURRENCY_MISMATCH)
        rule_trace.append(
            RuleTraceItem(
                rule_name="currency_match",
                passed=False,
                decision=PolicyDecision.DENY,
                reason_code=ReasonCode.CURRENCY_MISMATCH,
                details={
                    "proposal_currency": proposal.currency,
                    "policy_currency": policy.currency,
                },
            )
        )

    # 2. Deny blocked categories / merchants / agent key scope mismatch
    normalized_category = proposal.category.lower().strip()

    # Agent API Key scope check (if request is initiated by a scoped agent key)
    if proposal.agent_allowed_categories is not None:
        agent_allowed = [c.lower().strip() for c in proposal.agent_allowed_categories]
        if agent_allowed and normalized_category not in agent_allowed:
            deny_reasons.append(ReasonCode.AGENT_KEY_CATEGORY_UNAUTHORIZED)
            rule_trace.append(
                RuleTraceItem(
                    rule_name="agent_key_category_scope",
                    passed=False,
                    decision=PolicyDecision.DENY,
                    reason_code=ReasonCode.AGENT_KEY_CATEGORY_UNAUTHORIZED,
                    details={
                        "category": proposal.category,
                        "allowed_by_agent_key": proposal.agent_allowed_categories,
                    },
                )
            )

    if (
        proposal.agent_max_tx_amount_paise is not None
        and proposal.amount_paise > proposal.agent_max_tx_amount_paise
    ):
        deny_reasons.append(ReasonCode.PER_TX_LIMIT_EXCEEDED)
        rule_trace.append(
            RuleTraceItem(
                rule_name="agent_key_per_tx_cap",
                passed=False,
                decision=PolicyDecision.DENY,
                reason_code=ReasonCode.PER_TX_LIMIT_EXCEEDED,
                details={
                    "amount_paise": proposal.amount_paise,
                    "agent_max_tx_cap": proposal.agent_max_tx_amount_paise,
                },
            )
        )

    blocked_categories = [c.lower().strip() for c in policy.blocked_categories]
    if normalized_category in blocked_categories:
        deny_reasons.append(ReasonCode.CATEGORY_BLOCKED)
        rule_trace.append(
            RuleTraceItem(
                rule_name="category_not_blocked",
                passed=False,
                decision=PolicyDecision.DENY,
                reason_code=ReasonCode.CATEGORY_BLOCKED,
                details={"category": proposal.category},
            )
        )

    allowed_categories = [c.lower().strip() for c in policy.allowed_categories]
    if allowed_categories and normalized_category not in allowed_categories:
        deny_reasons.append(ReasonCode.CATEGORY_BLOCKED)
        rule_trace.append(
            RuleTraceItem(
                rule_name="category_allowed",
                passed=False,
                decision=PolicyDecision.DENY,
                reason_code=ReasonCode.CATEGORY_BLOCKED,
                details={"category": proposal.category, "allowed": allowed_categories},
            )
        )

    if policy.purpose:
        # Check purpose alignment
        policy_purpose = policy.purpose.lower().strip()
        proposal_purpose = proposal.purpose.lower().strip()
        policy_tokens = set(policy_purpose.replace("_", " ").split())
        proposal_tokens = set(proposal_purpose.replace("_", " ").split()) | set(
            normalized_category.replace("_", " ").split()
        )
        tokens_overlap = bool(policy_tokens & proposal_tokens)
        if (
            not tokens_overlap
            and policy_purpose not in proposal_purpose
            and proposal_purpose not in policy_purpose
            and normalized_category not in policy_purpose
            and (not allowed_categories or normalized_category not in allowed_categories)
        ):
            deny_reasons.append(ReasonCode.PURPOSE_MISMATCH)
            rule_trace.append(
                RuleTraceItem(
                    rule_name="purpose_match",
                    passed=False,
                    decision=PolicyDecision.DENY,
                    reason_code=ReasonCode.PURPOSE_MISMATCH,
                    details={
                        "proposal_purpose": proposal.purpose,
                        "policy_purpose": policy.purpose,
                    },
                )
            )


    # 3. Category Envelope Limits Evaluation
    matching_envelope = None
    for env in policy.envelopes:
        if env.category_code.lower().strip() == normalized_category and env.is_active:
            matching_envelope = env
            break

    if matching_envelope is not None:
        # Check envelope-specific per-tx limit
        if proposal.amount_paise > matching_envelope.per_tx_limit_paise:
            deny_reasons.append(ReasonCode.PER_TX_LIMIT_EXCEEDED)
            rule_trace.append(
                RuleTraceItem(
                    rule_name="category_envelope_per_tx_limit",
                    passed=False,
                    decision=PolicyDecision.DENY,
                    reason_code=ReasonCode.PER_TX_LIMIT_EXCEEDED,
                    details={
                        "amount_paise": proposal.amount_paise,
                        "envelope_per_tx_limit": matching_envelope.per_tx_limit_paise,
                        "envelope": matching_envelope.name,
                    },
                )
            )

        # Check envelope remaining balance
        env_committed = ledger.get_category_committed_paise(matching_envelope.category_code)
        env_remaining = matching_envelope.allocated_paise - env_committed
        if proposal.amount_paise > env_remaining:
            deny_reasons.append(ReasonCode.EXCEEDS_CATEGORY_ENVELOPE)
            rule_trace.append(
                RuleTraceItem(
                    rule_name="category_envelope_budget",
                    passed=False,
                    decision=PolicyDecision.DENY,
                    reason_code=ReasonCode.EXCEEDS_CATEGORY_ENVELOPE,
                    details={
                        "amount_paise": proposal.amount_paise,
                        "envelope_allocated": matching_envelope.allocated_paise,
                        "envelope_committed": env_committed,
                        "envelope_remaining": env_remaining,
                        "envelope": matching_envelope.name,
                    },
                )
            )
        else:
            rule_trace.append(
                RuleTraceItem(
                    rule_name="category_envelope_budget",
                    passed=True,
                    decision=PolicyDecision.APPROVE,
                    reason_code=None,
                    details={
                        "envelope": matching_envelope.name,
                        "remaining": env_remaining,
                    },
                )
            )

    # 4. Deny amount limits (Per-tx, Total Available, Daily)
    if proposal.amount_paise > policy.per_transaction_limit_paise:
        deny_reasons.append(ReasonCode.PER_TX_LIMIT_EXCEEDED)
        rule_trace.append(
            RuleTraceItem(
                rule_name="per_transaction_limit",
                passed=False,
                decision=PolicyDecision.DENY,
                reason_code=ReasonCode.PER_TX_LIMIT_EXCEEDED,
                details={
                    "amount_paise": proposal.amount_paise,
                    "per_tx_limit": policy.per_transaction_limit_paise,
                },
            )
        )

    available_budget = policy.total_limit_paise - ledger.total_committed_paise
    if proposal.amount_paise > available_budget:
        deny_reasons.append(ReasonCode.INSUFFICIENT_AVAILABLE_BUDGET)
        rule_trace.append(
            RuleTraceItem(
                rule_name="available_budget",
                passed=False,
                decision=PolicyDecision.DENY,
                reason_code=ReasonCode.INSUFFICIENT_AVAILABLE_BUDGET,
                details={
                    "amount_paise": proposal.amount_paise,
                    "available_budget": available_budget,
                    "total_limit": policy.total_limit_paise,
                    "total_committed": ledger.total_committed_paise,
                },
            )
        )

    daily_remaining = policy.daily_limit_paise - ledger.daily_spent_paise
    if proposal.amount_paise > daily_remaining:
        deny_reasons.append(ReasonCode.DAILY_LIMIT_EXCEEDED)
        rule_trace.append(
            RuleTraceItem(
                rule_name="daily_limit",
                passed=False,
                decision=PolicyDecision.DENY,
                reason_code=ReasonCode.DAILY_LIMIT_EXCEEDED,
                details={
                    "amount_paise": proposal.amount_paise,
                    "daily_remaining": daily_remaining,
                    "daily_limit": policy.daily_limit_paise,
                },
            )
        )

    # 5. Trust and risk score calculation
    trust_score, risk_score = compute_trust_and_risk(proposal)

    # If any deny reason triggered, return DENY immediately
    if deny_reasons:
        return EvaluationResult(
            decision=PolicyDecision.DENY,
            reason_codes=deny_reasons,
            risk_score=risk_score,
            trust_score=trust_score,
            rule_trace=rule_trace,
            input_snapshot={
                "policy_id": str(policy.id),
                "policy_version": policy.version,
                "proposal_id": str(proposal.proposal_id),
                "amount_paise": proposal.amount_paise,
                "category": proposal.category,
                "merchant_id": proposal.merchant_id,
            },
        )

    # 6. Check review triggers
    # Envelope-level auto approval threshold check (if envelope has stricter threshold)
    threshold_to_check = policy.approval_threshold_paise
    if matching_envelope is not None and matching_envelope.auto_approve_threshold_paise > 0:
        threshold_to_check = min(
            policy.approval_threshold_paise, matching_envelope.auto_approve_threshold_paise
        )

    if proposal.amount_paise > threshold_to_check:
        review_reasons.append(ReasonCode.AMOUNT_THRESHOLD_REVIEW)
        rule_trace.append(
            RuleTraceItem(
                rule_name="auto_approval_threshold",
                passed=False,
                decision=PolicyDecision.REQUIRE_APPROVAL,
                reason_code=ReasonCode.AMOUNT_THRESHOLD_REVIEW,
                details={
                    "amount_paise": proposal.amount_paise,
                    "threshold_paise": threshold_to_check,
                },
            )
        )

    if proposal.is_price_surge:
        review_reasons.append(ReasonCode.SURGE_SPIKE_REVIEW)
        rule_trace.append(
            RuleTraceItem(
                rule_name="price_surge_protection",
                passed=False,
                decision=PolicyDecision.REQUIRE_APPROVAL,
                reason_code=ReasonCode.SURGE_SPIKE_REVIEW,
                details={"amount_paise": proposal.amount_paise, "surge_detected": True},
            )
        )

    if proposal.is_new_merchant and policy.new_merchant_requires_approval:
        review_reasons.append(ReasonCode.NEW_MERCHANT_REVIEW)
        rule_trace.append(
            RuleTraceItem(
                rule_name="new_merchant_check",
                passed=False,
                decision=PolicyDecision.REQUIRE_APPROVAL,
                reason_code=ReasonCode.NEW_MERCHANT_REVIEW,
                details={"merchant_id": proposal.merchant_id},
            )
        )

    if trust_score < policy.min_trust_score_auto_approve:
        review_reasons.append(ReasonCode.LOW_TRUST_REVIEW)
        rule_trace.append(
            RuleTraceItem(
                rule_name="trust_score_check",
                passed=False,
                decision=PolicyDecision.REQUIRE_APPROVAL,
                reason_code=ReasonCode.LOW_TRUST_REVIEW,
                details={
                    "trust_score": trust_score,
                    "min_required": policy.min_trust_score_auto_approve,
                },
            )
        )

    if proposal.user_requested_review:
        review_reasons.append(ReasonCode.USER_REQUESTED_REVIEW)
        rule_trace.append(
            RuleTraceItem(
                rule_name="explicit_user_review",
                passed=False,
                decision=PolicyDecision.REQUIRE_APPROVAL,
                reason_code=ReasonCode.USER_REQUESTED_REVIEW,
                details={},
            )
        )

    if review_reasons:
        return EvaluationResult(
            decision=PolicyDecision.REQUIRE_APPROVAL,
            reason_codes=review_reasons,
            risk_score=risk_score,
            trust_score=trust_score,
            rule_trace=rule_trace,
            input_snapshot={
                "policy_id": str(policy.id),
                "policy_version": policy.version,
                "proposal_id": str(proposal.proposal_id),
                "amount_paise": proposal.amount_paise,
                "category": proposal.category,
                "merchant_id": proposal.merchant_id,
            },
        )

    # 7. Otherwise Approve
    rule_trace.append(
        RuleTraceItem(
            rule_name="policy_compliant",
            passed=True,
            decision=PolicyDecision.APPROVE,
            reason_code=ReasonCode.WITHIN_POLICY,
            details={"trust_score": trust_score, "risk_score": risk_score},
        )
    )

    return EvaluationResult(
        decision=PolicyDecision.APPROVE,
        reason_codes=[ReasonCode.WITHIN_POLICY],
        risk_score=risk_score,
        trust_score=trust_score,
        rule_trace=rule_trace,
        input_snapshot={
            "policy_id": str(policy.id),
            "policy_version": policy.version,
            "proposal_id": str(proposal.proposal_id),
            "amount_paise": proposal.amount_paise,
            "category": proposal.category,
            "merchant_id": proposal.merchant_id,
        },
    )

