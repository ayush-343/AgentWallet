"""
Razorpay Payment Adapter for Test Mode order management,
signature verification, and webhook parsing.
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from dataclasses import dataclass

import httpx

from app.config import get_settings, is_placeholder


@dataclass(frozen=True)
class ProviderOrder:
    order_id: str
    amount_paise: int
    currency: str
    receipt: str


class PaymentProviderError(Exception):
    """Razorpay could not be reached, or refused the request."""


def _describe(response: httpx.Response) -> str:
    try:
        return str(response.json()["error"]["description"])
    except (ValueError, KeyError, TypeError):
        return f"HTTP {response.status_code}"


class RazorpayPaymentAdapter:
    """
    Razorpay Test Mode adapter handling order generation and HMAC SHA256 signature verification.
    """

    def __init__(
        self,
        key_id: str | None = None,
        key_secret: str | None = None,
        webhook_secret: str | None = None,
    ) -> None:
        settings = get_settings()
        self.key_id = key_id or settings.RAZORPAY_KEY_ID
        self.key_secret = key_secret or settings.RAZORPAY_KEY_SECRET
        self.webhook_secret = webhook_secret or settings.RAZORPAY_WEBHOOK_SECRET
        self.base_url = "https://api.razorpay.com/v1"

    @property
    def is_simulated(self) -> bool:
        """True without real keys. Razorpay is never called and no money can move."""
        return self.key_id.startswith("rzp_test_mock")

    @property
    def provider(self) -> str:
        return "simulated" if self.is_simulated else "razorpay"

    async def create_order(
        self,
        amount_paise: int,
        currency: str,
        receipt: str,
        notes: dict[str, str],
    ) -> ProviderOrder:
        """Create an order with Razorpay, or a clearly named simulated one without real keys."""
        if self.is_simulated:
            return ProviderOrder(
                order_id=f"order_sim_{uuid.uuid4().hex[:14]}",
                amount_paise=amount_paise,
                currency=currency,
                receipt=receipt,
            )
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self.base_url}/orders",
                    auth=(self.key_id, self.key_secret),
                    json={
                        "amount": amount_paise,
                        "currency": currency,
                        "receipt": receipt,
                        "notes": notes,
                        "payment_capture": 1,
                    },
                )
        except httpx.HTTPError as err:
            raise PaymentProviderError("Could not reach Razorpay. Try again.") from err
        if not response.is_success:
            raise PaymentProviderError(f"Razorpay refused the order: {_describe(response)}")
        order = response.json()
        return ProviderOrder(
            order_id=order["id"],
            amount_paise=order["amount"],
            currency=order["currency"],
            receipt=receipt,
        )

    def verify_checkout_signature(
        self,
        order_id: str,
        payment_id: str,
        signature: str,
    ) -> bool:
        """
        Verify Razorpay standard checkout payment signature using HMAC SHA256.
        Formula: HMAC_SHA256(order_id + "|" + payment_id, secret)
        """
        if not order_id or not payment_id or not signature or is_placeholder(self.key_secret):
            return False

        message = f"{order_id}|{payment_id}".encode()
        expected = hmac.new(
            self.key_secret.encode(),
            message,
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(expected.encode(), signature.encode())

    def generate_checkout_signature(self, order_id: str, payment_id: str) -> str:
        """Helper to generate valid signature for tests."""
        message = f"{order_id}|{payment_id}".encode()
        return hmac.new(
            self.key_secret.encode(),
            message,
            hashlib.sha256,
        ).hexdigest()

    def verify_webhook_signature(
        self,
        raw_body: bytes,
        signature: str,
    ) -> bool:
        """
        Verify Razorpay webhook signature using HMAC SHA256 of the raw body.
        Formula: HMAC_SHA256(raw_body, webhook_secret)
        """
        if not raw_body or not signature or is_placeholder(self.webhook_secret):
            return False

        expected = hmac.new(
            self.webhook_secret.encode(),
            raw_body,
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(expected.encode(), signature.encode())

    def generate_webhook_signature(self, raw_body: bytes) -> str:
        """Helper to generate valid webhook signature for tests."""
        return hmac.new(
            self.webhook_secret.encode(),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
