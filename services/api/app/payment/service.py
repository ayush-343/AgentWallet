"""
Payment and Checkout Service managing Razorpay orders, signature validation,
budget captures, and idempotent webhooks.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.models import PaymentAttempt, Proposal, WebhookEvent
from app.domain.enums import (
    ActorType,
    AggregateType,
    PaymentAttemptStatus,
    ProposalState,
    WebhookEventStatus,
)
from app.ledger.service import LedgerService
from app.payment.adapter import RazorpayPaymentAdapter
from app.repositories.proposal_repo import ProposalRepository


class PaymentStateError(Exception):
    """Raised on invalid proposal state for payment operations."""

    pass


class InvalidSignatureError(Exception):
    """Raised when a payment signature fails cryptographic verification."""

    pass


@dataclass(frozen=True)
class CheckoutSession:
    proposal_id: uuid.UUID
    order_id: str
    amount_paise: int
    currency: str
    key_id: str
    receipt: str
    notes: dict[str, str]
    item_name: str


@dataclass(frozen=True)
class PaymentVerificationResult:
    proposal_id: uuid.UUID
    payment_id: str
    order_id: str
    state: ProposalState
    status: PaymentAttemptStatus
    amount_paise: int
    currency: str


class PaymentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.proposal_repo = ProposalRepository(session)
        self.ledger_service = LedgerService(session)
        self.audit_service = AuditService(session)
        self.adapter = RazorpayPaymentAdapter()

    async def create_checkout(
        self,
        proposal_id: uuid.UUID,
        user_id: uuid.UUID,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
    ) -> CheckoutSession:
        """Create or reuse a Razorpay Test Mode checkout session for an approved proposal."""
        corr_id = correlation_id or f"corr-{uuid.uuid4()}"
        proposal = await self.proposal_repo.get_with_details(proposal_id, user_id)
        if not proposal:
            raise ValueError(f"Proposal {proposal_id} not found or not owned by user.")

        if proposal.state not in (
            ProposalState.APPROVED.value,
            ProposalState.CHECKOUT_CREATED.value,
        ):
            raise PaymentStateError(
                f"Cannot create checkout for proposal in state '{proposal.state}'."
            )

        # 1. Check for existing active attempt (idempotency)
        stmt = (
            select(PaymentAttempt)
            .where(
                PaymentAttempt.proposal_id == proposal.id,
                PaymentAttempt.status == PaymentAttemptStatus.CREATED.value,
            )
            .order_by(PaymentAttempt.created_at.desc())
        )
        result = await self.session.execute(stmt)
        existing_attempt = result.scalar_one_or_none()

        if existing_attempt and existing_attempt.provider_order_id:
            item_name = proposal.item_snapshot.get("name", "Procurement Item")
            notes_dict = {
                "proposal_id": str(proposal.id),
                "user_id": str(user_id),
                "policy_id": str(proposal.policy_id),
            }
            return CheckoutSession(
                proposal_id=proposal.id,
                order_id=existing_attempt.provider_order_id,
                amount_paise=existing_attempt.amount_paise,
                currency=existing_attempt.currency,
                key_id=self.adapter.key_id,
                receipt=existing_attempt.receipt,
                notes=notes_dict,
                item_name=item_name,
            )

        # 2. Derive receipt and create Razorpay order
        receipt = f"rcpt_{uuid.uuid4().hex[:12]}"
        notes = {
            "proposal_id": str(proposal.id),
            "user_id": str(user_id),
            "policy_id": str(proposal.policy_id),
        }

        provider_order = await self.adapter.create_order(
            amount_paise=proposal.amount_paise,
            currency=proposal.currency,
            receipt=receipt,
            notes=notes,
            idempotency_key=idempotency_key,
        )

        # 3. Record PaymentAttempt
        attempt = PaymentAttempt(
            proposal_id=proposal.id,
            provider="razorpay",
            provider_order_id=provider_order.order_id,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            status=PaymentAttemptStatus.CREATED.value,
            amount_paise=proposal.amount_paise,
            currency=proposal.currency,
            receipt=receipt,
        )
        self.session.add(attempt)

        proposal.state = ProposalState.CHECKOUT_CREATED
        await self.session.flush()

        await self.audit_service.log_event(
            aggregate_type=AggregateType.PAYMENT,
            aggregate_id=str(attempt.id),
            event_type="CHECKOUT_CREATED",
            actor_type=ActorType.USER,
            actor_id=str(user_id),
            correlation_id=corr_id,
            payload={
                "proposal_id": str(proposal.id),
                "order_id": provider_order.order_id,
                "amount_paise": proposal.amount_paise,
                "receipt": receipt,
            },
        )

        item_name = proposal.item_snapshot.get("name", "Procurement Item")
        return CheckoutSession(
            proposal_id=proposal.id,
            order_id=provider_order.order_id,
            amount_paise=provider_order.amount_paise,
            currency=provider_order.currency,
            key_id=self.adapter.key_id,
            receipt=receipt,
            notes=notes,
            item_name=item_name,
        )

    async def verify_payment(
        self,
        proposal_id: uuid.UUID,
        payment_id: str,
        order_id: str,
        signature: str,
        user_id: uuid.UUID,
        correlation_id: str | None = None,
    ) -> PaymentVerificationResult:
        """Verify checkout payment signature and finalize budget capture."""
        corr_id = correlation_id or f"corr-{uuid.uuid4()}"
        proposal = await self.proposal_repo.get_with_details(proposal_id, user_id)
        if not proposal:
            raise ValueError(f"Proposal {proposal_id} not found or not owned by user.")

        # Idempotent response if already paid
        if proposal.state == ProposalState.PAID.value:
            return PaymentVerificationResult(
                proposal_id=proposal.id,
                payment_id=payment_id,
                order_id=order_id,
                state=ProposalState.PAID,
                status=PaymentAttemptStatus.PAID,
                amount_paise=proposal.amount_paise,
                currency=proposal.currency,
            )

        stmt = (
            select(PaymentAttempt)
            .where(
                PaymentAttempt.proposal_id == proposal.id,
                PaymentAttempt.provider_order_id == order_id,
            )
            .order_by(PaymentAttempt.created_at.desc())
        )
        result = await self.session.execute(stmt)
        attempt = result.scalar_one_or_none()
        if not attempt:
            raise ValueError(f"Payment attempt for order {order_id} not found.")

        # Verify signature
        is_valid = self.adapter.verify_checkout_signature(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature,
        )

        if not is_valid:
            attempt.status = PaymentAttemptStatus.VERIFICATION_FAILED.value
            await self.session.flush()

            await self.audit_service.log_event(
                aggregate_type=AggregateType.PAYMENT,
                aggregate_id=str(attempt.id),
                event_type="PAYMENT_VERIFICATION_FAILED",
                actor_type=ActorType.USER,
                actor_id=str(user_id),
                correlation_id=corr_id,
                payload={
                    "proposal_id": str(proposal.id),
                    "order_id": order_id,
                    "payment_id": payment_id,
                },
            )
            raise InvalidSignatureError("Razorpay signature verification failed.")

        # Amount tamper detection — cross-verify that the payment attempt
        # amount matches the original proposal amount. Prevents attacks where
        # a client modifies the Razorpay order/checkout amount after creation.
        if attempt.amount_paise != proposal.amount_paise:
            attempt.status = PaymentAttemptStatus.VERIFICATION_FAILED.value
            await self.session.flush()

            await self.audit_service.log_event(
                aggregate_type=AggregateType.PAYMENT,
                aggregate_id=str(attempt.id),
                event_type="AMOUNT_TAMPER_DETECTED",
                actor_type=ActorType.SYSTEM,
                actor_id="tamper_detection",
                correlation_id=corr_id,
                payload={
                    "proposal_id": str(proposal.id),
                    "order_id": order_id,
                    "payment_id": payment_id,
                    "expected_paise": proposal.amount_paise,
                    "attempt_paise": attempt.amount_paise,
                },
            )
            raise InvalidSignatureError(
                "Payment amount mismatch detected — potential tampering."
            )

        # Update attempt & proposal

        attempt.provider_payment_id = payment_id
        attempt.signature = signature
        attempt.status = PaymentAttemptStatus.PAID.value

        proposal.state = ProposalState.PAID
        await self.session.flush()

        # Capture budget in ledger
        await self.ledger_service.capture_reservation(
            proposal_id=proposal.id,
            amount_paise=proposal.amount_paise,
            actor_type=ActorType.USER,
            actor_id=str(user_id),
            correlation_id=corr_id,
        )

        await self.audit_service.log_event(
            aggregate_type=AggregateType.PAYMENT,
            aggregate_id=str(attempt.id),
            event_type="PAYMENT_VERIFIED",
            actor_type=ActorType.USER,
            actor_id=str(user_id),
            correlation_id=corr_id,
            payload={
                "proposal_id": str(proposal.id),
                "order_id": order_id,
                "payment_id": payment_id,
                "amount_paise": proposal.amount_paise,
            },
        )

        return PaymentVerificationResult(
            proposal_id=proposal.id,
            payment_id=payment_id,
            order_id=order_id,
            state=ProposalState.PAID,
            status=PaymentAttemptStatus.PAID,
            amount_paise=proposal.amount_paise,
            currency=proposal.currency,
        )

    async def process_webhook(
        self,
        raw_body: bytes,
        signature: str | None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        """Process an inbound signed webhook event from Razorpay."""
        corr_id = correlation_id or f"corr-{uuid.uuid4()}"
        if not signature:
            raise InvalidSignatureError("Missing Razorpay webhook signature header.")

        # 1. Cryptographic validation
        if not self.adapter.verify_webhook_signature(raw_body, signature):
            raise InvalidSignatureError("Invalid Razorpay webhook signature.")

        payload_hash = hashlib.sha256(raw_body).hexdigest()
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as err:
            raise ValueError(f"Malformed webhook JSON body: {err}") from err

        event_id = payload.get("event_id") or payload.get("id") or f"evt_{payload_hash[:16]}"
        event_type = payload.get("event", "unknown")

        # 2. Check for duplicate event (idempotency)
        stmt = select(WebhookEvent).where(
            (WebhookEvent.provider_event_id == event_id)
            | (WebhookEvent.payload_hash == payload_hash)
        )
        res = await self.session.execute(stmt)
        existing_event = res.scalar_one_or_none()

        if existing_event and existing_event.status == WebhookEventStatus.PROCESSED.value:
            return {
                "status": "duplicate_acknowledged",
                "event_id": event_id,
                "event_type": event_type,
            }

        # 3. Record WebhookEvent
        if not existing_event:
            webhook_event = WebhookEvent(
                provider_event_id=event_id,
                event_type=event_type,
                payload_hash=payload_hash,
                payload=payload,
                status=WebhookEventStatus.RECEIVED.value,
            )
            self.session.add(webhook_event)
            await self.session.flush()
        else:
            webhook_event = existing_event

        # 4. Handle event types
        if event_type == "payment.captured":
            payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
            order_id = payment_entity.get("order_id")
            payment_id = payment_entity.get("id")
            notes = payment_entity.get("notes", {})
            prop_id_str = notes.get("proposal_id")

            if prop_id_str:
                try:
                    prop_id = uuid.UUID(prop_id_str)
                    proposal = await self.session.get(Proposal, prop_id)
                    if proposal and proposal.state != ProposalState.PAID.value:
                        proposal.state = ProposalState.PAID

                        # Find attempt and update
                        if order_id:
                            attempt_stmt = select(PaymentAttempt).where(
                                PaymentAttempt.proposal_id == prop_id,
                                PaymentAttempt.provider_order_id == order_id,
                            )
                            att_res = await self.session.execute(attempt_stmt)
                            att = att_res.scalar_one_or_none()
                            if att:
                                att.status = PaymentAttemptStatus.PAID.value
                                att.provider_payment_id = payment_id

                        # Capture budget
                        await self.ledger_service.capture_reservation(
                            proposal_id=prop_id,
                            amount_paise=proposal.amount_paise,
                            actor_type=ActorType.WEBHOOK,
                            correlation_id=corr_id,
                        )
                except Exception:
                    pass

        elif event_type == "payment.failed":
            payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
            order_id = payment_entity.get("order_id")
            if order_id:
                attempt_stmt = select(PaymentAttempt).where(
                    PaymentAttempt.provider_order_id == order_id
                )
                att_res = await self.session.execute(attempt_stmt)
                att = att_res.scalar_one_or_none()
                if att:
                    att.status = PaymentAttemptStatus.PAYMENT_FAILED.value

        # 5. Mark as processed
        webhook_event.status = WebhookEventStatus.PROCESSED.value
        await self.session.flush()

        await self.audit_service.log_event(
            aggregate_type=AggregateType.PAYMENT,
            aggregate_id=str(webhook_event.id),
            event_type="WEBHOOK_PROCESSED",
            actor_type=ActorType.WEBHOOK,
            correlation_id=corr_id,
            payload={
                "event_id": event_id,
                "event_type": event_type,
                "status": "PROCESSED",
            },
        )

        return {
            "status": "processed",
            "event_id": event_id,
            "event_type": event_type,
        }
