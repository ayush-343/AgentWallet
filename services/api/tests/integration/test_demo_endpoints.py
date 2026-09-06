"""
Integration tests for Demo Endpoints: Catalog discovery, Policy budget breakdown,
and Proposals listing.
"""

import pytest
from httpx import AsyncClient

from seeds.seed_demo import async_seed_demo_data


@pytest.mark.asyncio
async def test_catalog_discovery(client: AsyncClient) -> None:
    # 1. Seed demo data
    from app.dependencies import get_db

    override_db = client._transport.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    async for db_session in override_db():
        await async_seed_demo_data(db_session)
        break

    # 2. List catalog
    res = await client.get("/api/v1/catalog")
    assert res.status_code == 200
    items = res.json()
    assert len(items) >= 4
    item_ids = [item["id"] for item in items]
    assert "paper-a4-ream" in item_ids
    assert "chair-ergonomic" in item_ids
    assert "gambling-chips-100" in item_ids
    assert "monitor-4k-pro" in item_ids


@pytest.mark.asyncio
async def test_policy_budget_and_proposal_listing(client: AsyncClient) -> None:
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

    # 3. Check budget endpoint
    budget_res = await client.get(f"/api/v1/policies/{policy_id}/budget")
    assert budget_res.status_code == 200
    bdata = budget_res.json()
    assert bdata["total_limit_paise"] == 1500000
    assert bdata["available_budget_paise"] == 1500000
    assert bdata["total_reserved_paise"] == 0
    assert bdata["total_captured_paise"] == 0

    # 4. Create proposal run (₹800 Paper)
    run_res = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Buy A4 copier paper"},
    )
    assert run_res.status_code == 201

    # 5. Check updated budget endpoint
    budget_res_2 = await client.get(f"/api/v1/policies/{policy_id}/budget")
    assert budget_res_2.status_code == 200
    bdata_2 = budget_res_2.json()
    assert bdata_2["total_reserved_paise"] == 80000
    assert bdata_2["available_budget_paise"] == 1420000


    # 6. List proposals endpoint
    props_res = await client.get("/api/v1/proposals")
    assert props_res.status_code == 200
    props = props_res.json()
    assert len(props) >= 1
    assert props[0]["amount_paise"] == 80000
    assert props[0]["state"] == "APPROVED"
