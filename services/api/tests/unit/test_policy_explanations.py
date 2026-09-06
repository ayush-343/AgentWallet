"""
Unit tests for policy reason code human-readable explanations.
"""

from app.domain.enums import ReasonCode
from app.policy_engine.explanations import explain_reason_code


def test_explain_within_policy() -> None:
    exp = explain_reason_code(ReasonCode.WITHIN_POLICY)
    assert "compliant" in exp.lower()


def test_explain_amount_threshold_review() -> None:
    exp = explain_reason_code(
        ReasonCode.AMOUNT_THRESHOLD_REVIEW,
        {"amount_paise": 450000, "threshold_paise": 200000},
    )
    assert "4,500.00" in exp
    assert "2,000.00" in exp
    assert "approval" in exp.lower()


def test_explain_new_merchant_review() -> None:
    exp = explain_reason_code(
        ReasonCode.NEW_MERCHANT_REVIEW,
        {"merchant_id": "new-furniture-mart"},
    )
    assert "new-furniture-mart" in exp
    assert "new" in exp.lower()


def test_explain_category_blocked() -> None:
    exp = explain_reason_code(
        ReasonCode.CATEGORY_BLOCKED,
        {"category": "gambling"},
    )
    assert "gambling" in exp
    assert "blocked" in exp.lower()


def test_explain_per_tx_limit_exceeded() -> None:
    exp = explain_reason_code(
        ReasonCode.PER_TX_LIMIT_EXCEEDED,
        {"amount_paise": 250000, "per_tx_limit": 200000},
    )
    assert "2,500.00" in exp
    assert "2,000.00" in exp


def test_explain_insufficient_budget() -> None:
    exp = explain_reason_code(
        ReasonCode.INSUFFICIENT_AVAILABLE_BUDGET,
        {"amount_paise": 80000, "available_budget": 50000},
    )
    assert "800.00" in exp
    assert "500.00" in exp
