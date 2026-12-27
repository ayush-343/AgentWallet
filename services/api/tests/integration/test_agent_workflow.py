"""
Integration tests for Agent Run workflow and procurement execution (/api/v1/agent/runs).
"""

import pytest
from httpx import AsyncClient

from seeds.seed_demo import async_seed_demo_data


@pytest.mark.asyncio
async def test_agent_workflow_full_matrix(client: AsyncClient) -> None:
    # 1. We seed demo data into the test DB
    from app.dependencies import get_db

    override_db = client._transport.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    async for db_session in override_db():
        await async_seed_demo_data(db_session)
        break

    # 2. Create a policy for the test with ₹10,000 limit
    policy_payload = {
        "name": "Office Supplies Demo Policy",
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

    # Case 1: Auto-Approve Flow (₹800 Paper <= ₹2,000 threshold)
    run_1_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Buy A4 copier paper"},
    )
    assert run_1_res.status_code == 201
    r1 = run_1_res.json()
    assert r1["decision"] == "APPROVE"
    assert r1["state"] == "APPROVED"
    assert r1["next_action"] == "CREATE_CHECKOUT"
    assert r1["amount_paise"] == 80000
    assert r1["trust_score"] == 90
    assert "WITHIN_POLICY" in r1["reason_codes"]

    # Case 2: Require Human Approval Flow (₹4,500 Chair > ₹2,000 threshold)
    run_2_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Order ergonomic mesh office chair"},
    )
    assert run_2_res.status_code == 201
    r2 = run_2_res.json()
    assert r2["decision"] == "REQUIRE_APPROVAL"
    assert r2["state"] == "PENDING_APPROVAL"
    assert r2["next_action"] == "REQUIRE_HUMAN_APPROVAL"
    assert r2["amount_paise"] == 450000
    assert "AMOUNT_THRESHOLD_REVIEW" in r2["reason_codes"]

    # Case 3: Denied Category Flow (Gambling Chips)
    run_3_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Buy casino chips for poker night"},
    )
    assert run_3_res.status_code == 201
    r3 = run_3_res.json()
    assert r3["decision"] == "DENY"
    assert r3["state"] == "DENIED"
    assert r3["next_action"] == "NONE"
    assert "CATEGORY_BLOCKED" in r3["reason_codes"]

    # Case 4: Denied Budget Limit Exceeded Flow (₹28,000 Monitor > ₹10,000 limit)
    run_4_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Buy 4K Pro monitor display"},
    )
    assert run_4_res.status_code == 201
    r4 = run_4_res.json()
    assert r4["decision"] == "DENY"
    assert r4["state"] == "DENIED"
    assert "INSUFFICIENT_AVAILABLE_BUDGET" in r4["reason_codes"]
