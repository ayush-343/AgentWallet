"""
Integration tests for Agent API Keys and Category Envelope Enforcement.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from seeds.seed_demo import async_seed_demo_data


@pytest.mark.asyncio
async def test_agent_key_crud_and_auth(client: AsyncClient) -> None:
    # 1. Seed demo database
    from app.dependencies import get_db

    override_db = client._transport.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    async for db_session in override_db():
        await async_seed_demo_data(db_session)
        break

    # 2. Create a new scoped Agent API Key
    create_key_res = await client.post(
        "/api/v1/agent-keys",
        json={
            "name": "Kubernetes AutoScaler Bot",
            "allowed_categories": ["cloud_compute"],
            "max_tx_amount_paise": 300000,
        },
    )
    assert create_key_res.status_code == 201
    key_data = create_key_res.json()
    assert key_data["name"] == "Kubernetes AutoScaler Bot"
    assert "agw_live_" in key_data["raw_key"]
    assert key_data["allowed_categories"] == ["cloud_compute"]
    raw_api_key = key_data["raw_key"]
    key_id = key_data["id"]

    # 3. List keys and verify masked prefix
    list_keys_res = await client.get("/api/v1/agent-keys")
    assert list_keys_res.status_code == 200
    all_keys = list_keys_res.json()
    assert any(k["id"] == key_id for k in all_keys)

    # 4. Get active policy
    pol_res = await client.get("/api/v1/policies/active")
    assert pol_res.status_code == 200
    policy_id = pol_res.json()["id"]

    # 5. Execute run with authorized category using Bearer Token
    run_auth_res = await client.post(
        "/api/v1/agent/runs",
        headers={"Authorization": f"Bearer {raw_api_key}"},
        json={
            "policy_id": policy_id,
            "request": "Purchase EC2 cloud compute credits",
            "catalog_item_id": "aws-compute-credit",
        },
    )
    assert run_auth_res.status_code == 201
    run_data = run_auth_res.json()
    assert run_data["decision"] == "APPROVE"
    assert run_data["state"] == "APPROVED"

    # 6. Execute run with unauthorized category using the same key -> DENY (AGENT_KEY_CATEGORY_UNAUTHORIZED)
    run_unauth_res = await client.post(
        "/api/v1/agent/runs",
        headers={"Authorization": f"Bearer {raw_api_key}"},
        json={
            "policy_id": policy_id,
            "request": "Buy A4 copier paper",
            "catalog_item_id": "paper-a4-ream",
        },
    )
    assert run_unauth_res.status_code == 201
    unauth_data = run_unauth_res.json()
    assert unauth_data["decision"] == "DENY"
    assert "AGENT_KEY_CATEGORY_UNAUTHORIZED" in unauth_data["reason_codes"]

    # 7. Price Surge Detection -> REQUIRE_APPROVAL (SURGE_SPIKE_REVIEW)
    surge_run_res = await client.post(
        "/api/v1/agent/runs",
        headers={"Authorization": f"Bearer {raw_api_key}"},
        json={
            "policy_id": policy_id,
            "request": "Purchase EC2 cloud compute credits",
            "catalog_item_id": "aws-compute-credit",
            "is_price_surge": True,
        },
    )
    assert surge_run_res.status_code == 201
    surge_data = surge_run_res.json()
    assert surge_data["decision"] == "REQUIRE_APPROVAL"
    assert "SURGE_SPIKE_REVIEW" in surge_data["reason_codes"]

    # 8. Revoke key
    delete_key_res = await client.delete(f"/api/v1/agent-keys/{key_id}")
    assert delete_key_res.status_code == 204

    # 9. Verify revoked key is inactive
    list_after = await client.get("/api/v1/agent-keys")
    revoked_key = next((k for k in list_after.json() if k["id"] == key_id), None)
    assert revoked_key is not None
    assert revoked_key["is_active"] is False
