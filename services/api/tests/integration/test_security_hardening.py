"""
Integration and security tests verifying AgentWallet's financial-grade hardening controls.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BudgetLedgerEntry, PaymentAttempt, Policy, Proposal
from app.domain.enums import (
    LedgerEntryStatus,
    LedgerKind,
    PaymentAttemptStatus,
    ProposalState,
)
from app.middleware.security import (
    SECURITY_HEADERS,
    InMemoryRateLimiter,
    expire_stale_reservations_task,
)
from app.payment.service import InvalidSignatureError, PaymentService
from seeds.seed_demo import async_seed_demo_data


@pytest.mark.asyncio
async def test_security_headers_present_on_responses(client: AsyncClient) -> None:
    """Verify financial-grade security headers are attached to every API response."""
    resp = await client.get("/healthz")
    assert resp.status_code == 200

    hsts = SECURITY_HEADERS["Strict-Transport-Security"]
    assert resp.headers.get("Strict-Transport-Security") == hsts
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("X-XSS-Protection") == "1; mode=block"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "checkout.razorpay.com" in (resp.headers.get("Content-Security-Policy") or "")
    assert resp.headers.get("Cache-Control") == "no-store, no-cache, must-revalidate, private"


@pytest.mark.asyncio
async def test_payload_body_size_limit_enforcement(client: AsyncClient) -> None:
    """Verify request bodies exceeding 512KB are rejected with 413 Payload Too Large."""
    oversized_text = "A" * (600 * 1024)  # 600KB payload
    resp = await client.post(
        "/api/v1/agent/runs",
        headers={"Content-Length": str(len(oversized_text))},
        content=oversized_text,
    )
    assert resp.status_code == 413
    data = resp.json()
    assert data["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_in_memory_rate_limiter_sliding_window() -> None:
    """Unit test the in-memory sliding-window rate limiter."""
    limiter = InMemoryRateLimiter()
    ip = "192.168.1.100"
    path = "/api/v1/payments/verify"  # Limit: 10 per 60s

    for i in range(10):
        is_limited, remaining, retry_after = limiter.is_rate_limited(ip, path)
        assert not is_limited
        assert remaining == 9 - i
        assert retry_after == 0

    # 11th request must be rate limited
    is_limited, remaining, retry_after = limiter.is_rate_limited(ip, path)
    assert is_limited
    assert remaining == 0
    assert retry_after > 0


@pytest.mark.asyncio
async def test_amount_tamper_detection_in_verification(client: AsyncClient) -> None:
    """Verify that tampering with the payment amount triggers instant rejection and audit."""
    from app.dependencies import get_db

    override_db = client._transport.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    async for session in override_db():
        await async_seed_demo_data(session)

        # Create proposal with 80000 paise (₹800)
        pol_stmt = Policy.__table__.select().where(Policy.status == "ACTIVE")
        pol = (await session.execute(pol_stmt)).first()
        assert pol is not None
        user_id = pol.user_id
        policy_id = pol.id

        proposal = Proposal(
            id=uuid.uuid4(),
            run_id=uuid.uuid4(),
            policy_id=policy_id,
            user_id=user_id,
            catalog_item_id="paper-a4-ream",
            item_snapshot={"name": "A4 Paper", "amount_paise": 80000},
            purpose_snapshot="Supplies",
            amount_paise=80000,
            currency="INR",
            agent_rationale="Procurement",
            state=ProposalState.APPROVED.value,
        )
        session.add(proposal)

        # Create payment attempt with TAMPERED amount (e.g. 50000 paise instead of 80000)
        attempt = PaymentAttempt(
            id=uuid.uuid4(),
            proposal_id=proposal.id,
            provider="razorpay",
            provider_order_id="order_tamper_test_123",
            amount_paise=50000,  # Tampered amount
            currency="INR",
            receipt="rcpt_tamper_123",
            status=PaymentAttemptStatus.CREATED.value,
        )
        session.add(attempt)
        await session.commit()

        # Try to verify payment
        payment_service = PaymentService(session)
        valid_sig = payment_service.adapter.generate_checkout_signature(
            order_id="order_tamper_test_123",
            payment_id="pay_test_tamper_456",
        )

        with pytest.raises(InvalidSignatureError) as exc_info:
            await payment_service.verify_payment(
                proposal_id=proposal.id,
                payment_id="pay_test_tamper_456",
                order_id="order_tamper_test_123",
                signature=valid_sig,
                user_id=user_id,
            )

        assert "amount mismatch" in str(exc_info.value).lower()
        break


@pytest.mark.asyncio
async def test_reservation_expiry_cleanup_task(client: AsyncClient) -> None:
    """Verify that stale budget reservations (>15 min) are automatically expired."""
    from app.dependencies import get_db

    override_db = client._transport.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    async for session in override_db():
        await async_seed_demo_data(session)

        pol_stmt = Policy.__table__.select().where(Policy.status == "ACTIVE")
        pol = (await session.execute(pol_stmt)).first()
        assert pol is not None

        # Create an expired proposal and ledger entry from 30 minutes ago
        old_time = datetime.now(UTC) - timedelta(minutes=30)
        proposal = Proposal(
            id=uuid.uuid4(),
            run_id=uuid.uuid4(),
            policy_id=pol.id,
            user_id=pol.user_id,
            catalog_item_id="paper-a4-ream",
            item_snapshot={"name": "A4 Paper"},
            purpose_snapshot="Supplies",
            amount_paise=80000,
            currency="INR",
            agent_rationale="Procurement",
            state=ProposalState.APPROVED.value,
        )
        session.add(proposal)

        entry = BudgetLedgerEntry(
            id=uuid.uuid4(),
            policy_id=pol.id,
            proposal_id=proposal.id,
            category="facilities",
            kind=LedgerKind.RESERVE,
            amount_paise=80000,
            effective_date=datetime.now(UTC).date(),
            status=LedgerEntryStatus.ACTIVE,
            created_at=old_time,
        )
        session.add(entry)
        await session.commit()

        # Execute expiry task with factory
        active_session = session

        class MockSessionFactory:
            async def __aenter__(self) -> AsyncSession:
                return active_session  # noqa: B023  (the loop body runs once)

            async def __aexit__(self, *args: object) -> None:
                pass

            def __call__(self) -> MockSessionFactory:
                return self

        factory = MockSessionFactory()
        expired_count = await expire_stale_reservations_task(factory)

        assert expired_count >= 1
        await session.refresh(entry)
        assert entry.status == LedgerEntryStatus.EXPIRED
        await session.refresh(proposal)
        assert proposal.state == ProposalState.EXPIRED
        break
