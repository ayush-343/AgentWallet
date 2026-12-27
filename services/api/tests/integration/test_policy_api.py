"""
Integration tests for Policy API endpoints (/api/v1/policies).
"""

import pytest
from httpx import AsyncClient

from tests.helpers import edit_policy


@pytest.mark.asyncio
async def test_policy_crud_and_versioning(client: AsyncClient) -> None:
    # 1. Create initial policy version 1
    policy_payload_1 = {
        "name": "Office Supplies",
        "purpose": "office supplies",
        "currency": "INR",
        "total_limit_paise": 500000,
        "daily_limit_paise": 300000,
        "per_transaction_limit_paise": 200000,
        "approval_threshold_paise": 200000,
        "allowed_categories": ["office_supplies"],
        "blocked_categories": ["gambling"],
        "allowed_merchant_ids": ["demo-paper-co"],
        "new_merchant_requires_approval": True,
        "min_trust_score_auto_approve": 70,
    }

    res1 = await client.post("/api/v1/policies", json=policy_payload_1)
    assert res1.status_code == 201
    data1 = res1.json()
    assert data1["name"] == "Office Supplies"
    assert data1["version"] == 1
    assert data1["status"] == "ACTIVE"
    policy_1_id = data1["id"]

    # 2. Create updated policy version 2 (with higher limit)
    policy_payload_2 = {
        "name": "Office Supplies v2",
        "purpose": "office supplies",
        "currency": "INR",
        "total_limit_paise": 800000,
        "daily_limit_paise": 400000,
        "per_transaction_limit_paise": 300000,
        "approval_threshold_paise": 250000,
        "allowed_categories": ["office_supplies", "stationery"],
        "blocked_categories": ["gambling"],
        "allowed_merchant_ids": ["demo-paper-co"],
        "new_merchant_requires_approval": True,
        "min_trust_score_auto_approve": 70,
    }

    res2 = await client.post("/api/v1/policies", json=policy_payload_2)
    assert res2.status_code == 201
    data2 = res2.json()
    assert data2["version"] == 2
    assert data2["status"] == "ACTIVE"
    policy_2_id = data2["id"]

    # 3. Verify that version 1 is now ARCHIVED and version 2 is ACTIVE
    get_v1 = await client.get(f"/api/v1/policies/{policy_1_id}")
    assert get_v1.status_code == 200
    assert get_v1.json()["status"] == "ARCHIVED"

    get_active = await client.get("/api/v1/policies/active")
    assert get_active.status_code == 200
    assert get_active.json()["id"] == policy_2_id
    assert get_active.json()["version"] == 2

    # 4. Reactivate version 1 explicitly
    res_activate = await client.post(f"/api/v1/policies/{policy_1_id}/activate")
    assert res_activate.status_code == 200
    assert res_activate.json()["status"] == "ACTIVE"

    # Verify version 2 is now ARCHIVED
    get_v2 = await client.get(f"/api/v1/policies/{policy_2_id}")
    assert get_v2.json()["status"] == "ARCHIVED"

    # 5. List all policies
    list_res = await client.get("/api/v1/policies")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 2


@pytest.mark.asyncio
async def test_policy_creation_validation_error(client: AsyncClient) -> None:
    # Negative limit should fail schema validation with 400
    invalid_payload = {
        "name": "Invalid Policy",
        "purpose": "test",
        "currency": "INR",
        "total_limit_paise": -500,
        "daily_limit_paise": 300000,
        "per_transaction_limit_paise": 200000,
        "approval_threshold_paise": 200000,
    }

    res = await client.post("/api/v1/policies", json=invalid_payload)
    assert res.status_code == 400
    data = res.json()
    assert data["error"]["code"] == "VALIDATION_ERROR"


async def test_saving_a_policy_leaves_exactly_one_active(client: AsyncClient, seeded: None) -> None:
    """Going back to an old version and then saving used to leave two active policies."""
    first = (await client.get("/api/v1/policies/active")).json()
    await edit_policy(client, name="Second")
    await client.post(f"/api/v1/policies/{first['id']}/activate")
    third = await edit_policy(client, name="Third")
    policies = (await client.get("/api/v1/policies")).json()
    assert [p["id"] for p in policies if p["status"] == "ACTIVE"] == [third["id"]]
