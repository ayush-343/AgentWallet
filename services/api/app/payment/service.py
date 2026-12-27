"""
Checkout, payment confirmation and webhooks.

The browser and Razorpay's webhook both report payments, in any order and more than once.
Both go through `_settle`, under the wallet lock, so a payment is spent exactly once.
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.base import utc_now
from app.db.models import PaymentAttempt, Proposal, WebhookEvent
from app.domain.enums import (
    ActorType,
    AggregateType,
    PaymentAttemptStatus,
    ProposalState,
    WebhookEventStatus,
)
from app.ledger.service import LedgerService
from app.payment.adapter import ProviderOrder, RazorpayPaymentAdapter
from app.repositories.wallet_repo import lock_wallet

logger = logging.getLogger("agentwallet.payments")

CAN_CHECK_OUT = (
    ProposalState.APPROVED,
    ProposalState.CHECKOUT_CREATED,
    ProposalState.PAYMENT_FAILED,
)


class PaymentStateError(Exception):
    """Raised on invalid proposal state for payment operations."""


class InvalidSignatureError(Exception):
    """Raised when a payment signature fails cryptographic verification."""


@dataclass(frozen=True)
class Actor:
    type: ActorType
    id: str | None = None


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
    simulated: bool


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
        self.ledger_service = LedgerService(session)
        self.audit_service = AuditService(session)
        self.adapter = RazorpayPaymentAdapter()

    async def create_checkout(
        self,
        proposal_id: uuid.UUID,
        user_id: uuid.UUID,
        actor: Actor | None = None,
        correlation_id: str | None = None,
    ) -> CheckoutSession:
        """Open a Razorpay order for an approved proposal, or return the one it already has."""
        actor = actor or Actor(ActorType.USER, str(user_id))
        proposal = await self._get_proposal(proposal_id, user_id)
        self._require_state(proposal, *CAN_CHECK_OUT)
        notes = {
            "proposal_id": str(proposal.id),
            "user_id": str(user_id),
            "policy_id": str(proposal.policy_id),
        }

        # The network call comes before the lock, so a slow Razorpay blocks nobody. If two
        # checkouts race, the loser's order is dropped here and can never be paid.
        order: ProviderOrder | None = None
        if not await self._find_attempt(proposal.id):
            order = await self.adapter.create_order(
                amount_paise=proposal.amount_paise,
                currency=proposal.currency,
                receipt=f"rcpt_{uuid.uuid4().hex[:12]}",
                notes=notes,
            )

        await lock_wallet(self.session, user_id)
        proposal = await self._get_proposal(proposal_id, user_id)
        self._require_state(proposal, *CAN_CHECK_OUT)
        attempt = await self._find_attempt(proposal.id)
        if not attempt:
            if not order:  # pragma: no cover - attempts are never deleted
                raise PaymentStateError("The order for this purchase disappeared. Try again.")
            attempt = PaymentAttempt(
                proposal_id=proposal.id,
                provider=self.adapter.provider,
                provider_order_id=order.order_id,
                idempotency_key=str(uuid.uuid4()),
                status=PaymentAttemptStatus.CREATED,
                amount_paise=proposal.amount_paise,
                currency=proposal.currency,
                receipt=order.receipt,
            )
            self.session.add(attempt)

        if proposal.state != ProposalState.CHECKOUT_CREATED:
            if proposal.state == ProposalState.PAYMENT_FAILED:
                # The failure gave the money back, so a retry has to fit the budget again.
                await self.ledger_service.reserve_budget(
                    policy_id=proposal.policy_id,
                    proposal_id=proposal.id,
                    amount_paise=proposal.amount_paise,
                    category=proposal.item_snapshot.get("category"),
                    actor_type=actor.type,
                    actor_id=actor.id,
                    correlation_id=correlation_id,
                )
            attempt.status = PaymentAttemptStatus.CREATED
            proposal.state = ProposalState.CHECKOUT_CREATED
            await self.session.flush()
            await self._audit(proposal, attempt, "CHECKOUT_CREATED", actor, correlation_id)

        return CheckoutSession(
            proposal_id=proposal.id,
            order_id=attempt.provider_order_id or "",
            amount_paise=attempt.amount_paise,
            currency=attempt.currency,
            key_id=self.adapter.key_id,
            receipt=attempt.receipt,
            notes=notes,
            item_name=proposal.item_snapshot.get("name", "Purchase"),
            simulated=self.adapter.is_simulated,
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
        """Confirm the payment that Razorpay's checkout reported to the browser."""
        actor = Actor(ActorType.USER, str(user_id))
        await lock_wallet(self.session, user_id)
        proposal = await self._get_proposal(proposal_id, user_id)
        attempt = await self._get_attempt_by_order(order_id)
        if not attempt or attempt.proposal_id != proposal.id:
            raise ValueError(f"Payment attempt for order {order_id} not found.")

        if not self.adapter.verify_checkout_signature(order_id, payment_id, signature):
            if attempt.status != PaymentAttemptStatus.PAID:
                attempt.status = PaymentAttemptStatus.VERIFICATION_FAILED
            await self._audit(
                proposal,
                attempt,
                "PAYMENT_VERIFICATION_FAILED",
                actor,
                correlation_id,
                payment_id=payment_id,
            )
            raise InvalidSignatureError("Razorpay signature verification failed.")

        if attempt.amount_paise != proposal.amount_paise:
            attempt.status = PaymentAttemptStatus.VERIFICATION_FAILED
            await self._audit(
                proposal,
                attempt,
                "PAYMENT_AMOUNT_MISMATCH",
                Actor(ActorType.SYSTEM),
                correlation_id,
                payment_id=payment_id,
                expected_paise=proposal.amount_paise,
            )
            raise InvalidSignatureError("Payment amount mismatch detected.")

        await self._settle(proposal, attempt, payment_id, actor, correlation_id, signature)
        return PaymentVerificationResult(
            proposal_id=proposal.id,
            payment_id=attempt.provider_payment_id or payment_id,
            order_id=order_id,
            state=ProposalState(proposal.state),
            status=PaymentAttemptStatus(attempt.status),
            amount_paise=proposal.amount_paise,
            currency=proposal.currency,
        )

    async def simulate_payment(
        self,
        proposal_id: uuid.UUID,
        user_id: uuid.UUID,
        succeeds: bool,
        correlation_id: str | None = None,
    ) -> None:
        """Stand in for Razorpay when there are no keys. Refused as soon as there are."""
        if not self.adapter.is_simulated:
            raise PaymentStateError("Razorpay is connected, so payments cannot be simulated.")
        actor = Actor(ActorType.USER, str(user_id))
        await lock_wallet(self.session, user_id)
        proposal = await self._get_proposal(proposal_id, user_id)
        self._require_state(proposal, ProposalState.CHECKOUT_CREATED)
        attempt = await self._find_attempt(proposal.id)
        if not attempt:
            raise PaymentStateError("Check out before paying.")
        if succeeds:
            payment_id = f"pay_sim_{uuid.uuid4().hex[:14]}"
            await self._settle(proposal, attempt, payment_id, actor, correlation_id)
        else:
            await self._fail(proposal, attempt, actor, correlation_id)

    async def process_webhook(
        self,
        raw_body: bytes,
        signature: str | None,
        event_id: str | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Handle a signed webhook. Errors propagate, so nothing is saved and Razorpay sends it again.
        """
        if not signature or not self.adapter.verify_webhook_signature(raw_body, signature):
            raise InvalidSignatureError("Missing or invalid Razorpay webhook signature.")

        payload = json.loads(raw_body)
        payload_hash = hashlib.sha256(raw_body).hexdigest()
        event_id = event_id or payload.get("event_id") or f"evt_{payload_hash[:16]}"
        event_type = payload.get("event", "unknown")
        result = {"event_id": event_id, "event_type": event_type}

        # The event id is not covered by the signature, so the body is compared too.
        seen = await self.session.execute(
            select(WebhookEvent.id).where(
                (WebhookEvent.provider_event_id == event_id)
                | (WebhookEvent.payload_hash == payload_hash)
            )
        )
        if seen.first():
            return {**result, "status": "duplicate_acknowledged"}

        payment = payload.get("payload", {}).get("payment", {}).get("entity", {})
        handled = event_type in ("payment.captured", "payment.failed") and await self._apply(
            event_type, payment, correlation_id
        )
        event_status = WebhookEventStatus.PROCESSED if handled else WebhookEventStatus.IGNORED
        self.session.add(
            WebhookEvent(
                provider_event_id=event_id,
                event_type=event_type,
                payload_hash=payload_hash,
                payload=payload,
                status=event_status,
                processed_at=utc_now(),
            )
        )
        await self.session.flush()
        return {**result, "status": event_status.value.lower()}

    async def _apply(
        self, event_type: str, payment: dict[str, Any], correlation_id: str | None
    ) -> bool:
        """Update the purchase this webhook is about. False if it changes nothing."""
        actor = Actor(ActorType.WEBHOOK, "razorpay")
        attempt = await self._get_attempt_by_order(payment.get("order_id"))
        if not attempt:
            logger.warning("Webhook %s is about an order we did not create", event_type)
            return False
        proposal = await self.session.get_one(Proposal, attempt.proposal_id)
        await lock_wallet(self.session, proposal.user_id)
        await self.session.refresh(proposal)
        await self.session.refresh(attempt)

        if event_type == "payment.failed":
            return await self._fail(proposal, attempt, actor, correlation_id)

        paid = (payment.get("amount"), payment.get("currency", attempt.currency))
        if paid != (attempt.amount_paise, attempt.currency):
            await self._audit(
                proposal,
                attempt,
                "PAYMENT_AMOUNT_MISMATCH",
                actor,
                correlation_id,
                payment_id=payment.get("id"),
                paid_paise=payment.get("amount"),
            )
            return False
        await self._settle(proposal, attempt, payment["id"], actor, correlation_id)
        return True

    async def _settle(
        self,
        proposal: Proposal,
        attempt: PaymentAttempt,
        payment_id: str,
        actor: Actor,
        correlation_id: str | None,
        signature: str | None = None,
    ) -> None:
        """Record a confirmed payment. The second confirmation of one changes nothing."""
        if proposal.state == ProposalState.PAID:
            return
        await self.ledger_service.capture_reservation(
            proposal_id=proposal.id,
            amount_paise=attempt.amount_paise,
            actor_type=actor.type,
            actor_id=actor.id,
            correlation_id=correlation_id,
        )
        attempt.status = PaymentAttemptStatus.PAID
        attempt.provider_payment_id = payment_id
        attempt.signature = signature
        proposal.state = ProposalState.PAID
        await self.session.flush()
        await self._audit(
            proposal, attempt, "PAYMENT_VERIFIED", actor, correlation_id, payment_id=payment_id
        )

    async def _fail(
        self,
        proposal: Proposal,
        attempt: PaymentAttempt,
        actor: Actor,
        correlation_id: str | None,
    ) -> bool:
        """Give the money back. Ignored unless the purchase is waiting for payment."""
        if proposal.state != ProposalState.CHECKOUT_CREATED:
            return False
        attempt.status = PaymentAttemptStatus.PAYMENT_FAILED
        proposal.state = ProposalState.PAYMENT_FAILED
        await self.session.flush()
        await self.ledger_service.release_reservation(
            proposal_id=proposal.id,
            reason="Payment failed",
            actor_type=actor.type,
            actor_id=actor.id,
            correlation_id=correlation_id,
        )
        await self._audit(proposal, attempt, "PAYMENT_FAILED", actor, correlation_id)
        return True

    async def _get_proposal(self, proposal_id: uuid.UUID, user_id: uuid.UUID) -> Proposal:
        """The proposal as it is in the database now, not as it was before a lock."""
        proposal = await self.session.get(Proposal, proposal_id, populate_existing=True)
        if not proposal or proposal.user_id != user_id:
            raise ValueError(f"Proposal {proposal_id} not found.")
        return proposal

    @staticmethod
    def _require_state(proposal: Proposal, *states: ProposalState) -> None:
        if proposal.state not in states:
            raise PaymentStateError(f"This purchase cannot be paid while it is {proposal.state}.")

    async def _find_attempt(self, proposal_id: uuid.UUID) -> PaymentAttempt | None:
        """This purchase's order with the provider in use. There is at most one."""
        result = await self.session.execute(
            select(PaymentAttempt)
            .where(
                PaymentAttempt.proposal_id == proposal_id,
                PaymentAttempt.provider == self.adapter.provider,
                PaymentAttempt.provider_order_id.is_not(None),
            )
            .order_by(PaymentAttempt.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def _get_attempt_by_order(self, order_id: str | None) -> PaymentAttempt | None:
        if not order_id:
            return None
        result = await self.session.execute(
            select(PaymentAttempt).where(PaymentAttempt.provider_order_id == order_id)
        )
        return result.scalar_one_or_none()

    async def _audit(
        self,
        proposal: Proposal,
        attempt: PaymentAttempt,
        event_type: str,
        actor: Actor,
        correlation_id: str | None,
        **details: Any,
    ) -> None:
        await self.audit_service.log_event(
            user_id=proposal.user_id,
            aggregate_type=AggregateType.PAYMENT,
            aggregate_id=str(attempt.id),
            event_type=event_type,
            actor_type=actor.type,
            actor_id=actor.id,
            correlation_id=correlation_id,
            payload={
                "proposal_id": str(proposal.id),
                "order_id": attempt.provider_order_id,
                "amount_paise": attempt.amount_paise,
                "provider": attempt.provider,
                **details,
            },
        )
