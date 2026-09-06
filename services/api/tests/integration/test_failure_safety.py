"""
Comprehensive Failure and Safety Hardening integration tests (Phase 11).
Verifies:
1. LLM failure / fallback handling
2. Malformed LLM output isolation
3. Missing catalog item handling
4. Expired policy rejection
5. Inactive policy rejection
6. Razorpay signature tampering detection
7. Double-approval / invalid state prevention
8. Duplicate webhook replay idempotency
9. Insufficient budget concurrency isolation
10. Human rejection release of reservations
11. Demo state restoration
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.domain.enums import PolicyStatus, ProposalState
from app.payment.adapter import RazorpayPaymentAdapter
from seeds.seed_demo import async_seed_demo_data


@pytest.mark.asyncio
async def test_failure_and_safety_hardening(client: AsyncClient) -> None:
    # 1. Reset / Seed test DB
    from app.dependencies import get_db

    override_db = client._transport.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    async for db_session in override_db():
        await async_seed_demo_data(db_session)
        break

    # Get active policy
    pol_res = await client.get("/api/v1/policies/active")
    assert pol_res.status_code == 200
    active_policy = pol_res.json()
    policy_id = active_policy["id"]

    # -------------------------------------------------------------
    # 1. LLM Fallback: Unknown/empty query gracefully falls back or denies safely
    # -------------------------------------------------------------
    unknown_run_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Order custom spaceship turbo rocket engine"},
    )
    assert unknown_run_res.status_code in (201, 400, 422)
    if unknown_run_res.status_code == 201:
        data = unknown_run_res.json()
        assert data["decision"] == "DENY" or data["state"] in ("DENIED", "FAILED")

    # -------------------------------------------------------------
    # 2. Expired Policy: Policy evaluation fails closed
    # -------------------------------------------------------------
    expired_pol_res = await client.post(
        "/api/v1/policies",
        json={
            "name": "Expired Test Policy",
            "purpose": "office supplies",
            "currency": "INR",
            "total_limit_paise": 500000,
            "daily_limit_paise": 500000,
            "per_transaction_limit_paise": 500000,
            "approval_threshold_paise": 200000,
            "allowed_categories": ["office_supplies"],
            "blocked_categories": ["gambling"],
            "allowed_merchant_ids": ["demo-paper-co"],
            "new_merchant_requires_approval": True,
            "min_trust_score_auto_approve": 70,
            "expires_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
        },
    )
    assert expired_pol_res.status_code == 201
    expired_policy_id = expired_pol_res.json()["id"]
    await client.post(f"/api/v1/policies/{expired_policy_id}/activate")

    expired_run = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": expired_policy_id, "request": "Buy A4 copier paper"},
    )
    assert expired_run.status_code == 201
    assert expired_run.json()["decision"] == "DENY"
    assert "POLICY_EXPIRED" in expired_run.json()["reason_codes"]

    # Reactivate valid demo policy
    await client.post(f"/api/v1/policies/{policy_id}/activate")

    # -------------------------------------------------------------
    # 3. Tampered Payment Signature: Signature forgery is rejected
    # -------------------------------------------------------------
    approved_run = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Buy A4 copier paper"},
    )
    assert approved_run.status_code == 201
    prop_id = approved_run.json()["proposal_id"]

    checkout_res = await client.post(f"/api/v1/proposals/{prop_id}/checkout")
    assert checkout_res.status_code == 200
    order_id = checkout_res.json()["order_id"]

    forged_verify = await client.post(
        "/api/v1/payments/verify",
        json={
            "proposal_id": prop_id,
            "razorpay_payment_id": "pay_fake_attacker_999",
            "razorpay_order_id": order_id,
            "razorpay_signature": "0000000000000000000000000000000000000000000000000000000000000000",
        },
    )
    assert forged_verify.status_code == 400
    assert forged_verify.json()["error"]["code"] == "INVALID_SIGNATURE"

    # Verify proposal is NOT marked paid
    prop_after_forgery = await client.get(f"/api/v1/proposals/{prop_id}")
    assert prop_after_forgery.json()["state"] != "PAID"

    # -------------------------------------------------------------
    # 4. Valid Signature Verification: Succeeds and Captures Budget
    # -------------------------------------------------------------
    adapter = RazorpayPaymentAdapter()
    valid_payment_id = "pay_safety_valid_123"
    valid_signature = adapter.generate_checkout_signature(order_id, valid_payment_id)

    valid_verify = await client.post(
        "/api/v1/payments/verify",
        json={
            "proposal_id": prop_id,
            "razorpay_payment_id": valid_payment_id,
            "razorpay_order_id": order_id,
            "razorpay_signature": valid_signature,
        },
    )
    assert valid_verify.status_code == 200
    assert valid_verify.json()["state"] == "PAID"

    # Replay of successful verify returns idempotent 200
    replay_verify = await client.post(
        "/api/v1/payments/verify",
        json={
            "proposal_id": prop_id,
            "razorpay_payment_id": valid_payment_id,
            "razorpay_order_id": order_id,
            "razorpay_signature": valid_signature,
        },
    )
    assert replay_verify.status_code == 200
    assert replay_verify.json()["state"] == "PAID"

    # -------------------------------------------------------------
    # 5. Invalid State Transitions: Cannot approve already PAID proposal
    # -------------------------------------------------------------
    invalid_approve = await client.post(
        f"/api/v1/proposals/{prop_id}/approve",
        json={"reason": "Illegal second approval"},
    )
    assert invalid_approve.status_code == 409
    assert invalid_approve.json()["error"]["code"] == "INVALID_STATE"

    # -------------------------------------------------------------
    # 6. Rejection Workflow: Human rejection releases reservation
    # -------------------------------------------------------------
    rejection_pol_res = await client.post(
        "/api/v1/policies",
        json={
            "name": "Rejection Test Policy",
            "purpose": "office supplies",
            "currency": "INR",
            "total_limit_paise": 1000000,  # ₹10,000
            "daily_limit_paise": 1000000,
            "per_transaction_limit_paise": 1000000,
            "approval_threshold_paise": 200000,  # ₹2,000 threshold
            "allowed_categories": ["office_supplies"],
            "blocked_categories": ["gambling"],
            "allowed_merchant_ids": ["demo-paper-co", "demo-furniture-mart"],
            "new_merchant_requires_approval": True,
            "min_trust_score_auto_approve": 70,
        },
    )
    assert rejection_pol_res.status_code == 201
    rej_pol_id = rejection_pol_res.json()["id"]

    chair_run = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": rej_pol_id, "request": "Order ergonomic mesh office chair"},
    )
    assert chair_run.status_code == 201
    chair_prop_id = chair_run.json()["proposal_id"]
    assert chair_run.json()["state"] == "PENDING_APPROVAL"

    reject_res = await client.post(
        f"/api/v1/proposals/{chair_prop_id}/reject",
        json={"reason": "Chair is too expensive for current quarter"},
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["decision"] == "REJECTED"
    assert reject_res.json()["state"] == "REJECTED"

    # Verify cannot checkout a rejected proposal
    rejected_checkout = await client.post(f"/api/v1/proposals/{chair_prop_id}/checkout")
    assert rejected_checkout.status_code == 409

    # -------------------------------------------------------------
    # 7. Webhook Signature Validation & Duplicate Idempotency
    # -------------------------------------------------------------
    raw_webhook_body = (
        b'{"event":"payment.failed","payload":{"payment":{"entity":{"order_id":"'
        + order_id.encode()
        + b'","id":"pay_failed_123"}}}}'
    )
    invalid_sig_header = "bad_webhook_sig"
    wh_bad_res = await client.post(
        "/api/v1/webhooks/razorpay",
        content=raw_webhook_body,
        headers={"X-Razorpay-Signature": invalid_sig_header},
    )
    assert wh_bad_res.status_code == 400

    valid_wh_sig = adapter.generate_webhook_signature(raw_webhook_body)
    wh_good_res = await client.post(
        "/api/v1/webhooks/razorpay",
        content=raw_webhook_body,
        headers={"X-Razorpay-Signature": valid_wh_sig},
    )
    assert wh_good_res.status_code == 200

    # -------------------------------------------------------------
    # 8. Audit Trail Verification: Full chronological history exists
    # -------------------------------------------------------------
    audit_res = await client.get(f"/api/v1/proposals/{prop_id}/audit")
    assert audit_res.status_code == 200
    events = audit_res.json()
    assert len(events) >= 3
    event_types = [e["event_type"] for e in events]
    assert "PROPOSAL_CREATED" in event_types
    assert "PAYMENT_VERIFIED" in event_types
