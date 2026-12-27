"""
Unit tests for configuration safety and validation rules.
"""

import pytest
from pydantic import ValidationError

from app.config import DEMO_PASSWORD, SensitiveRedactor, Settings


def test_valid_settings() -> None:
    settings = Settings(
        APP_ENV="development",
        RAZORPAY_KEY_ID="rzp_test_validkey",
        NEXT_PUBLIC_RAZORPAY_KEY_ID="rzp_test_validkey",
        RAZORPAY_KEY_SECRET="test_secret",
        RAZORPAY_WEBHOOK_SECRET="test_wh_secret",
        FEATURE_RAZORPAY_ENABLED=True,
    )
    assert settings.APP_ENV == "development"
    assert settings.RAZORPAY_KEY_ID.startswith("rzp_test_")


def test_rejects_live_key_in_non_prod() -> None:
    with pytest.raises(ValidationError, match="must use a Test Mode Razorpay Key"):
        Settings(
            APP_ENV="development",
            RAZORPAY_KEY_ID="rzp_live_forbidden",
            NEXT_PUBLIC_RAZORPAY_KEY_ID="rzp_live_forbidden",
        )


def test_rejects_key_mismatch() -> None:
    with pytest.raises(ValidationError, match="must match"):
        Settings(
            APP_ENV="development",
            RAZORPAY_KEY_ID="rzp_test_key_a",
            NEXT_PUBLIC_RAZORPAY_KEY_ID="rzp_test_key_b",
        )


def test_rejects_secret_in_client_vars() -> None:
    with pytest.raises(ValidationError, match="contains forbidden keyword"):
        Settings(
            NEXT_PUBLIC_API_BASE_URL="http://localhost:8000/api/v1/secret_token",
        )


def test_redactor_masks_sensitive_values() -> None:
    redactor = SensitiveRedactor(secrets=["my_secret_token_123", "secret_pass"])
    sample_log = "Error with secret token my_secret_token_123 and auth Bearer eyJhbGciOi"
    redacted = redactor.redact(sample_log)
    assert "my_secret_token_123" not in redacted
    assert "[REDACTED]" in redacted


SAFE_PRODUCTION = {
    "APP_ENV": "production",
    "RAZORPAY_KEY_ID": "rzp_test_a",
    "NEXT_PUBLIC_RAZORPAY_KEY_ID": "rzp_test_a",
    "APP_SECRET_KEY": "k3" * 20,
    "AUDIT_SECRET_KEY": "q7" * 20,
    "OWNER_PASSWORD": "a long private password",
    "DEMO_MODE": False,
}


@pytest.mark.parametrize(
    "unsafe",
    [
        {"APP_SECRET_KEY": "replace_with_a_long_random_secret"},
        {"AUDIT_SECRET_KEY": "replace_with_a_different_long_random_secret"},
        {"OWNER_PASSWORD": DEMO_PASSWORD},
    ],
)
def test_production_refuses_published_secrets(unsafe: dict[str, str]) -> None:
    """These values are in the public repo, so anyone could forge a session or a record."""
    assert Settings(**SAFE_PRODUCTION).APP_ENV == "production"
    with pytest.raises(ValidationError, match=next(iter(unsafe))):
        Settings(**{**SAFE_PRODUCTION, **unsafe})


def test_a_public_demo_may_use_the_published_password() -> None:
    settings = Settings(**{**SAFE_PRODUCTION, "DEMO_MODE": True, "OWNER_PASSWORD": DEMO_PASSWORD})
    assert settings.DEMO_MODE
