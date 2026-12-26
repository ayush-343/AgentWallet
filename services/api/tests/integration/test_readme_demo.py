"""
The README demo, run in the order it is presented and without a reset in between.
"""

import pytest
from httpx import AsyncClient

from app.dependencies import get_db
from app.main import app
from seeds.seed_demo import DEMO_ENVELOPES, async_seed_demo_data


@pytest.fixture
async def seeded_client(client: AsyncClient) -> AsyncClient:
    async for session in app.dependency_overrides[get_db]():
        await async_seed_demo_data(session)
    return client


async def test_demo_scenarios_in_readme_order(seeded_client: AsyncClient) -> None:
    client = seeded_client
    policy_id = (await client.get("/api/v1/policies/active")).json()["id"]

    async def ask(request: str) -> dict[str, str]:
        response = await client.post(
            "/api/v1/agent/runs", json={"policy_id": policy_id, "request": request}
        )
        assert response.status_code == 201, response.text
        result: dict[str, str] = response.json()
        return result

    async def reserved() -> int:
        budget = (await client.get(f"/api/v1/policies/{policy_id}/budget")).json()
        total: int = budget["total_reserved_paise"]
        return total

    paper = await ask("Buy A4 copier paper for the office")
    assert (paper["decision"], paper["amount_paise"]) == ("APPROVE", 80000)
    assert await reserved() == 80000

    chair = await ask("Order an ergonomic office chair")
    assert (chair["decision"], chair["amount_paise"]) == ("REQUIRE_APPROVAL", 450000)
    assert await reserved() == 80000
    approval = await client.post(
        f"/api/v1/proposals/{chair['proposal_id']}/approve", json={"reason": "Needed"}
    )
    assert approval.status_code == 200
    assert await reserved() == 530000

    chips = await ask("Buy casino chips")
    assert (chips["decision"], chips["amount_paise"]) == ("DENY", 100000)
    monitor = await ask("Buy a 4K monitor")
    assert (monitor["decision"], monitor["amount_paise"]) == ("DENY", 2800000)
    assert await reserved() == 530000


async def test_demo_envelopes_add_up_to_the_budget(seeded_client: AsyncClient) -> None:
    policy = (await seeded_client.get("/api/v1/policies/active")).json()
    assert sum(e["allocated_paise"] for e in DEMO_ENVELOPES) == policy["total_limit_paise"]
