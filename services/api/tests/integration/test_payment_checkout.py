"""
Integration tests for Razorpay Checkout Order creation and Payment Signature Verification.
"""

import pytest
from httpx import AsyncClient

from app.payment.adapter import RazorpayPaymentAdapter
from seeds.seed_demo import async_seed_demo_data


@pytest.mark.asyncio
async def test_checkout_and_verification_lifecycle(client: AsyncClient) -> None:
    # 1. Seed demo data
    from app.dependencies import get_db

    override_db = client._transport.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    async for db_session in override_db():
        await async_seed_demo_data(db_session)
        break

    # 2. Get active policy
    pol_res = await client.get("/api/v1/policies/active")
    assert pol_res.status_code == 200
    policy_id = pol_res.json()["id"]

    # 3. Create approved proposal for Paper (₹800)
    run_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Buy A4 copier paper"},
    )
    assert run_res.status_code == 201
    prop_id = run_res.json()["proposal_id"]
    assert run_res.json()["state"] == "APPROVED"

    # 4. Create Razorpay Checkout Order
    checkout_res = await client.post(f"/api/v1/proposals/{prop_id}/checkout")
    assert checkout_res.status_code == 200
    cdata = checkout_res.json()
    assert cdata["order_id"].startswith("order_")
    assert cdata["amount_paise"] == 80000
    assert cdata["currency"] == "INR"
    order_id = cdata["order_id"]

    # 5. Calling checkout again returns the same order (Idempotency)
    dup_checkout_res = await client.post(f"/api/v1/proposals/{prop_id}/checkout")
    assert dup_checkout_res.status_code == 200
    assert dup_checkout_res.json()["order_id"] == order_id

    # 6. Attempt verification with invalid signature -> 400 Bad Request
    invalid_verify_res = await client.post(
        "/api/v1/payments/verify",
        json={
            "proposal_id": prop_id,
            "razorpay_payment_id": "pay_test_999",
            "razorpay_order_id": order_id,
            "razorpay_signature": "invalid_fake_signature",
        },
    )
    assert invalid_verify_res.status_code == 400
    assert invalid_verify_res.json()["error"]["code"] == "INVALID_SIGNATURE"

    # 7. Complete verification with valid HMAC SHA256 signature
    adapter = RazorpayPaymentAdapter()
    payment_id = "pay_test_valid_12345"
    valid_sig = adapter.generate_checkout_signature(order_id, payment_id)

    valid_verify_res = await client.post(
        "/api/v1/payments/verify",
        json={
            "proposal_id": prop_id,
            "razorpay_payment_id": payment_id,
            "razorpay_order_id": order_id,
            "razorpay_signature": valid_sig,
        },
    )
    assert valid_verify_res.status_code == 200
    vdata = valid_verify_res.json()
    assert vdata["state"] == "PAID"
    assert vdata["status"] == "PAID"

    # 8. Check proposal state is PAID
    get_prop = await client.get(f"/api/v1/proposals/{prop_id}")
    assert get_prop.status_code == 200
    assert get_prop.json()["state"] == "PAID"
