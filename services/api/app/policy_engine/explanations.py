"""
Human-readable explanation generator for policy evaluation reason codes and rule traces.
"""

from __future__ import annotations

from typing import Any

from app.domain.enums import ReasonCode


def explain_reason_code(reason_code: ReasonCode, details: dict[str, Any] | None = None) -> str:
    """Generate a descriptive, human-friendly explanation for a reason code."""
    details = details or {}

    if reason_code == ReasonCode.WITHIN_POLICY:
        return (
            "Purchase proposal is compliant with all active budget, category, "
            "merchant, and risk rules."
        )

    if reason_code == ReasonCode.POLICY_INACTIVE:
        return "Policy is currently not active."

    if reason_code == ReasonCode.POLICY_EXPIRED:
        expires = details.get("expires_at", "earlier date")
        return f"Policy expired on {expires}."

    if reason_code == ReasonCode.CURRENCY_MISMATCH:
        prop_c = details.get("proposal_currency", "unknown")
        pol_c = details.get("policy_currency", "unknown")
        return f"Currency mismatch: proposal uses '{prop_c}', but policy requires '{pol_c}'."

    if reason_code == ReasonCode.CATEGORY_BLOCKED:
        cat = details.get("category", "unspecified")
        return f"Category '{cat}' is blocked by policy or not in allowed categories."

    if reason_code == ReasonCode.PURPOSE_MISMATCH:
        prop_p = details.get("proposal_purpose", "unspecified")
        pol_p = details.get("policy_purpose", "unspecified")
        return (
            f"Purpose mismatch: proposal purpose '{prop_p}' does not match "
            f"policy purpose '{pol_p}'."
        )

    if reason_code == ReasonCode.PER_TX_LIMIT_EXCEEDED:
        amount_paise = details.get("amount_paise", 0)
        limit_paise = details.get("per_tx_limit", 0)
        return (
            f"Per-transaction limit exceeded: requested ₹{amount_paise / 100:,.2f} "
            f"exceeds limit of ₹{limit_paise / 100:,.2f}."
        )

    if reason_code == ReasonCode.INSUFFICIENT_AVAILABLE_BUDGET:
        amount_paise = details.get("amount_paise", 0)
        avail_paise = details.get("available_budget", 0)
        return (
            f"Insufficient budget: requested ₹{amount_paise / 100:,.2f} exceeds "
            f"remaining available budget of ₹{avail_paise / 100:,.2f}."
        )

    if reason_code == ReasonCode.DAILY_LIMIT_EXCEEDED:
        amount_paise = details.get("amount_paise", 0)
        daily_rem_paise = details.get("daily_remaining", 0)
        return (
            f"Daily spending cap exceeded: requested ₹{amount_paise / 100:,.2f} exceeds "
            f"daily remaining limit of ₹{daily_rem_paise / 100:,.2f}."
        )

    if reason_code == ReasonCode.AMOUNT_THRESHOLD_REVIEW:
        amount_paise = details.get("amount_paise", 0)
        thresh_paise = details.get("threshold_paise", 0)
        return (
            f"Needs human approval: amount ₹{amount_paise / 100:,.2f} exceeds the "
            f"auto-approval threshold of ₹{thresh_paise / 100:,.2f}."
        )

    if reason_code == ReasonCode.NEW_MERCHANT_REVIEW:
        merchant_id = details.get("merchant_id", "unspecified")
        return f"Needs human approval: merchant '{merchant_id}' is new and requires review."

    if reason_code == ReasonCode.LOW_TRUST_REVIEW:
        score = details.get("trust_score", 0)
        min_req = details.get("min_required", 0)
        return f"Needs human approval: trust score of {score}/100 is below required {min_req}/100."

    if reason_code == ReasonCode.HIGH_RISK_REVIEW:
        return "Needs human approval: risk score exceeds the allowed auto-approval threshold."

    if reason_code == ReasonCode.EXCEEDS_CATEGORY_ENVELOPE:
        amount_paise = details.get("amount_paise", 0)
        env_rem = details.get("envelope_remaining", 0)
        env_name = details.get("envelope", "category")
        return (
            f"Category envelope limit exceeded: requested ₹{amount_paise / 100:,.2f} exceeds "
            f"remaining budget of ₹{env_rem / 100:,.2f} for envelope '{env_name}'."
        )

    if reason_code == ReasonCode.CATEGORY_ENVELOPE_REVIEW:
        env_name = details.get("envelope", "category")
        return (
            "Needs human approval: transaction exceeds the auto-approval threshold "
            f"for envelope '{env_name}'."
        )

    if reason_code == ReasonCode.AGENT_KEY_CATEGORY_UNAUTHORIZED:
        cat = details.get("category", "unspecified")
        return (
            f"Agent unauthorized: this agent API key is not permitted to spend in category '{cat}'."
        )

    if reason_code == ReasonCode.AGENT_KEY_INACTIVE:
        return "Agent API key is inactive or revoked."

    if reason_code == ReasonCode.SURGE_SPIKE_REVIEW:
        return (
            "Needs human approval: automated price surge protection detected "
            "an unexpected spike (>20%)."
        )

    if reason_code == ReasonCode.MALFORMED_INPUT:
        return "Purchase proposal contains invalid or missing monetary amounts."

    return f"Policy decision code: {reason_code.value}."
