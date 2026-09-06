"""
Unit tests for RazorpayPaymentAdapter signature validation and order generation.
"""

from app.payment.adapter import RazorpayPaymentAdapter


def test_verify_checkout_signature_valid() -> None:
    adapter = RazorpayPaymentAdapter(
        key_id="rzp_test_12345",
        key_secret="mock_secret_abc123",
    )
    order_id = "order_9A33XWu170gUtm"
    payment_id = "pay_29Ae07uhdu9w50"

    valid_signature = adapter.generate_checkout_signature(order_id, payment_id)
    assert adapter.verify_checkout_signature(order_id, payment_id, valid_signature) is True


def test_verify_checkout_signature_invalid() -> None:
    adapter = RazorpayPaymentAdapter(
        key_id="rzp_test_12345",
        key_secret="mock_secret_abc123",
    )
    order_id = "order_9A33XWu170gUtm"
    payment_id = "pay_29Ae07uhdu9w50"

    assert (
        adapter.verify_checkout_signature(order_id, payment_id, "invalid_tampered_signature")
        is False
    )


def test_verify_webhook_signature_valid() -> None:
    adapter = RazorpayPaymentAdapter(
        webhook_secret="mock_webhook_secret_789",
    )
    raw_body = b'{"event":"payment.captured","entity_id":"pay_123"}'
    valid_sig = adapter.generate_webhook_signature(raw_body)
    assert adapter.verify_webhook_signature(raw_body, valid_sig) is True


def test_verify_webhook_signature_tampered() -> None:
    adapter = RazorpayPaymentAdapter(
        webhook_secret="mock_webhook_secret_789",
    )
    raw_body = b'{"event":"payment.captured","entity_id":"pay_123"}'
    tampered_body = b'{"event":"payment.captured","entity_id":"pay_123","tampered":true}'
    valid_sig = adapter.generate_webhook_signature(raw_body)
    assert adapter.verify_webhook_signature(tampered_body, valid_sig) is False
