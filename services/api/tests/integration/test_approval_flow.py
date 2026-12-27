"""
Integration tests for Proposal Approval, Rejection, and Audit Timelines.
"""

import pytest
from httpx import AsyncClient

from seeds.seed_demo import async_seed_demo_data


@pytest.mark.asyncio
async def test_human_approval_and_rejection_flow(client: AsyncClient) -> None:
    # 1. Seed demo data
    from app.dependencies import get_db

    override_db = client._transport.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    async for db_session in override_db():
        await async_seed_demo_data(db_session)
        break

    # 2. Create a policy with ₹10,000 budget for testing multiple approvals
    policy_payload = {
        "name": "Approvals Test Policy",
        "purpose": "office supplies",
        "currency": "INR",
        "total_limit_paise": 1000000,  # ₹10,000.00
        "daily_limit_paise": 1000000,  # ₹10,000.00
        "per_transaction_limit_paise": 1000000,
        "approval_threshold_paise": 200000,  # ₹2,000.00
        "allowed_categories": ["office_supplies"],
        "blocked_categories": ["gambling"],
        "allowed_merchant_ids": ["staples-corporate", "steelcase-workplace"],
        "new_merchant_requires_approval": True,
        "min_trust_score_auto_approve": 70,
    }

    pol_res = await client.post("/api/v1/policies", json=policy_payload)
    assert pol_res.status_code == 201
    policy_id = pol_res.json()["id"]

    # 3. Create run for Chair (₹4,500 > ₹2,000 threshold -> PENDING_APPROVAL)
    run_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Order ergonomic mesh office chair"},
    )
    assert run_res.status_code == 201
    prop_id = run_res.json()["proposal_id"]

    # 4. Inspect proposal
    get_prop = await client.get(f"/api/v1/proposals/{prop_id}")
    assert get_prop.status_code == 200
    pdata = get_prop.json()
    assert pdata["state"] == "PENDING_APPROVAL"
    assert pdata["evaluation"] is not None
    assert pdata["evaluation"]["decision"] == "REQUIRE_APPROVAL"

    # 5. Approve proposal
    app_res = await client.post(
        f"/api/v1/proposals/{prop_id}/approve",
        json={"reason": "Approved for remote setup"},
    )
    assert app_res.status_code == 200
    app_data = app_res.json()
    assert app_data["decision"] == "APPROVED"
    assert app_data["state"] == "APPROVED"

    # 6. Second approval must fail with 409 Conflict
    dup_app = await client.post(f"/api/v1/proposals/{prop_id}/approve", json={})
    assert dup_app.status_code == 409
    assert dup_app.json()["error"]["code"] == "INVALID_STATE"

    # 7. Check proposal audit timeline
    audit_res = await client.get(f"/api/v1/proposals/{prop_id}/audit")
    assert audit_res.status_code == 200
    timeline = audit_res.json()
    assert len(timeline) >= 1
    event_types = [e["event_type"] for e in timeline]
    assert "PROPOSAL_CREATED" in event_types

    # 8. Create another proposal to test Rejection (Remaining budget is ₹5,500, chair is ₹4,500)
    run_2_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Order another ergonomic chair"},
    )
    assert run_2_res.status_code == 201
    prop_2_id = run_2_res.json()["proposal_id"]

    # Reject proposal
    rej_res = await client.post(
        f"/api/v1/proposals/{prop_2_id}/reject",
        json={"reason": "Not needed right now"},
    )
    assert rej_res.status_code == 200
    rej_data = rej_res.json()
    assert rej_data["decision"] == "REJECTED"
    assert rej_data["state"] == "REJECTED"
    assert rej_data["reason"] == "Not needed right now"


async def test_approvals_cannot_overspend_an_envelope(client: AsyncClient) -> None:
    """Two ₹2,400 requests are pending on a ₹4,000 envelope. Only one can be approved."""
    from app.dependencies import get_db

    override_db = client._transport.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    async for db_session in override_db():
        await async_seed_demo_data(db_session)
        break
    policy_id = (await client.get("/api/v1/policies/active")).json()["id"]

    pending = []
    for _ in range(2):
        run = await client.post(
            "/api/v1/agent/runs",
            json={
                "policy_id": policy_id,
                "request": "Buy Claude API quota",
                "catalog_item_id": "anthropic-claude-quota",
            },
        )
        assert run.json()["state"] == "PENDING_APPROVAL"
        pending.append(run.json()["proposal_id"])

    first = await client.post(f"/api/v1/proposals/{pending[0]}/approve", json={"reason": "ok"})
    assert first.status_code == 200

    second = await client.post(f"/api/v1/proposals/{pending[1]}/approve", json={"reason": "ok"})
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "INSUFFICIENT_BUDGET"
    assert "₹1,600.00" in second.json()["error"]["message"]

    # The refused request is untouched, so it can still be rejected or approved later.
    proposal = (await client.get(f"/api/v1/proposals/{pending[1]}")).json()
    assert proposal["state"] == "PENDING_APPROVAL"
    budget = (await client.get(f"/api/v1/policies/{policy_id}/budget")).json()
    saas = next(e for e in budget["envelopes"] if e["category_code"] == "saas_subscriptions")
    assert saas["committed_paise"] == 240000
