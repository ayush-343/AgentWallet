"""
Integration tests for Razorpay Inbound Webhook handling and idempotency (/api/v1/webhooks/razorpay).
"""

import json

import pytest
from httpx import AsyncClient

from app.payment.adapter import RazorpayPaymentAdapter
from seeds.seed_demo import async_seed_demo_data


@pytest.mark.asyncio
async def test_webhook_signature_and_idempotency(client: AsyncClient) -> None:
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

    # 3. Create approved proposal & checkout
    run_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Buy A4 copier paper"},
    )
    assert run_res.status_code == 201
    prop_id = run_res.json()["proposal_id"]

    checkout_res = await client.post(f"/api/v1/proposals/{prop_id}/checkout")
    assert checkout_res.status_code == 200
    order_id = checkout_res.json()["order_id"]

    # 4. Construct Razorpay webhook payload for payment.captured
    webhook_payload = {
        "event_id": "evt_test_razorpay_998877",
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_webhook_test_12345",
                    "order_id": order_id,
                    "amount": 80000,
                    "currency": "INR",
                    "status": "captured",
                    "notes": {
                        "proposal_id": prop_id,
                    },
                }
            }
        },
    }

    raw_body = json.dumps(webhook_payload).encode("utf-8")
    adapter = RazorpayPaymentAdapter()
    valid_webhook_sig = adapter.generate_webhook_signature(raw_body)

    # 5. Send webhook with invalid signature -> 400 Bad Request
    inv_res = await client.post(
        "/api/v1/webhooks/razorpay",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": "invalid_webhook_sig",
        },
    )
    assert inv_res.status_code == 400
    assert inv_res.json()["error"]["code"] == "INVALID_SIGNATURE"

    # 6. Send webhook with valid signature -> 200 OK (processed)
    valid_res = await client.post(
        "/api/v1/webhooks/razorpay",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": valid_webhook_sig,
        },
    )
    assert valid_res.status_code == 200
    assert valid_res.json()["status"] == "processed"

    # 7. Check proposal transitioned to PAID
    get_prop = await client.get(f"/api/v1/proposals/{prop_id}")
    assert get_prop.status_code == 200
    assert get_prop.json()["state"] == "PAID"

    # 8. Send duplicate webhook with identical body and signature -> 200 OK (duplicate_acknowledged)
    dup_res = await client.post(
        "/api/v1/webhooks/razorpay",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": valid_webhook_sig,
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["status"] == "duplicate_acknowledged"
