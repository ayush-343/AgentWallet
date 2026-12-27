"""
The README demo, run in the order it is presented and without a reset in between.
"""

from typing import Any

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

    async def ask(request: str, **body: Any) -> dict[str, Any]:
        response = await client.post(
            "/api/v1/agent/runs", json={"policy_id": policy_id, "request": request, **body}
        )
        assert response.status_code == 201, response.text
        result: dict[str, Any] = response.json()
        return result

    async def approve(run: dict[str, Any]) -> None:
        path = f"/api/v1/proposals/{run['proposal_id']}/approve"
        assert (await client.post(path, json={"reason": "Needed"})).status_code == 200

    async def reserved() -> int:
        budget = (await client.get(f"/api/v1/policies/{policy_id}/budget")).json()
        total: int = budget["total_reserved_paise"]
        return total

    pens = await ask("Buy 2 boxes of blue pens for the front desk, under ₹1,000 in total")
    assert (pens["decision"], pens["quantity"], pens["amount_paise"]) == ("APPROVE", 2, 70000)
    assert await reserved() == 70000

    ink = await ask("The printer in the office has run out of ink")
    assert (ink["decision"], ink["amount_paise"]) == ("REQUIRE_APPROVAL", 390000)
    assert await reserved() == 70000
    await approve(ink)
    assert await reserved() == 460000

    monitor = await ask("Order a 32-inch 4K monitor for the design team")
    assert (monitor["decision"], monitor["amount_paise"]) == ("DENY", 2800000)
    # What the agent suggests instead, and one click proposes
    cheaper = await ask(
        "Order a 32-inch 4K monitor for the design team", catalog_item_id="monitor-22-fhd"
    )
    assert (cheaper["decision"], cheaper["amount_paise"]) == ("REQUIRE_APPROVAL", 490000)

    fan = await ask("We need a ceiling fan")
    assert fan["proposal_id"] is None

    gpu = await ask("Reserve burst GPU capacity for tonight's training job")
    assert (gpu["decision"], gpu["amount_paise"]) == ("REQUIRE_APPROVAL", 180000)

    chips = await ask("Buy casino poker chips")
    assert (chips["decision"], chips["amount_paise"]) == ("DENY", 100000)
    assert await reserved() == 460000


async def test_demo_envelopes_add_up_to_the_budget(seeded_client: AsyncClient) -> None:
    policy = (await seeded_client.get("/api/v1/policies/active")).json()
    assert sum(e["allocated_paise"] for e in DEMO_ENVELOPES) == policy["total_limit_paise"]
