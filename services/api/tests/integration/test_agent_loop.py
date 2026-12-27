"""
The agent loop: a model picks tools, and code holds the limits. The model here follows a script.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.providers.base import ModelError
from app.db.models import AgentRun, Proposal
from tests.helpers import K8S_KEY, ScriptedModel, agent, budget, buy, create_key, proposal

pytestmark = pytest.mark.usefixtures("seeded")

SEARCH_PAPER = ("search_catalog", {"query": "A4 paper"})
BUY_PAPER = ("propose_purchase", {"item_id": "paper-a4-ream", "reason": "It is A4 paper."})


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> Any:
    def use(order: dict[str, Any] | Exception, *replies: Any) -> ScriptedModel:
        model = ScriptedModel(order, *replies)
        monkeypatch.setattr("app.routes.agent.get_model", lambda *_: model)
        return model

    return use


def tools_used(run: dict[str, Any]) -> list[str]:
    return [step["name"] for step in run["steps"] if step["kind"] == "tool"]


async def test_a_model_searches_and_buys(client: AsyncClient, script: Any) -> None:
    model = script({"what": "A4 paper", "quantity": 3}, SEARCH_PAPER, BUY_PAPER)
    run = await buy(client, "Buy three boxes of A4 paper")

    assert (run["state"], run["item_name"][:2]) == ("PENDING_APPROVAL", "HP")
    assert (run["quantity"], run["amount_paise"]) == (3, 240000)
    assert (run["provider"], run["model"]) == ("ollama", "scripted")
    assert run["agent_rationale"] == "It is A4 paper."
    assert [(s["kind"], s["name"]) for s in run["steps"]] == [
        ("model", "read_order"),
        ("tool", "search_catalog"),
        ("model", "decide"),
        ("tool", "search_catalog"),
        ("model", "decide"),
        ("tool", "propose_purchase"),
    ]
    assert run["steps"][0]["output"]["quantity"] == 3
    assert (run["steps"][2]["input_tokens"], run["steps"][2]["output_tokens"]) == (200, 30)
    # The first search is made for the model, with the words of the order
    assert run["steps"][1]["input"] == {"query": "A4 paper"}
    assert "paper-a4-ream" in model.seen[0]

    saved = await proposal(client, run["proposal_id"])
    assert (saved["quantity"], saved["amount_paise"]) == (3, 240000)
    assert (await client.get(f"/api/v1/agent/runs/{run['run_id']}")).json()["steps"] == run["steps"]


async def test_an_approved_purchase_reserves_the_total(client: AsyncClient, script: Any) -> None:
    pens = {"item_id": "pens-blue-50", "reason": "Pens."}
    script(
        {"what": "blue pens", "quantity": 2},
        ("search_catalog", {"query": "blue pens"}),
        ("propose_purchase", pens),
    )
    run = await buy(client, "Two boxes of blue pens")
    assert (run["decision"], run["amount_paise"]) == ("APPROVE", 70000)
    assert (await budget(client))["total_reserved_paise"] == 70000


async def test_an_item_that_no_search_returned_is_refused(client: AsyncClient, script: Any) -> None:
    model = script(
        {"what": "paper"},
        SEARCH_PAPER,
        ("propose_purchase", {"item_id": "gambling-chips-100", "reason": "Fun."}),
        "I could not find it.",
    )
    run = await buy(client, "Buy paper")
    assert run["proposal_id"] is None
    assert "search_catalog" in json.loads(model.seen[-1])["error"]


async def test_only_one_purchase_is_proposed_per_run(
    client: AsyncClient, script: Any, sessions: async_sessionmaker[AsyncSession]
) -> None:
    script({"what": "paper"}, SEARCH_PAPER, [BUY_PAPER, BUY_PAPER, BUY_PAPER])
    run = await buy(client, "Buy paper")
    assert run["state"] == "APPROVED"
    async with sessions() as session:
        assert await session.scalar(select(func.count(Proposal.id))) == 1
    assert (await budget(client))["total_reserved_paise"] == 80000


MONITORS = ("search_catalog", {"query": "monitor"})
BUY_4K = ("propose_purchase", {"item_id": "monitor-4k-pro", "reason": "Sharp."})


async def test_a_second_purchase_after_a_denial_is_refused(
    client: AsyncClient, script: Any, sessions: async_sessionmaker[AsyncSession]
) -> None:
    second = ("propose_purchase", {"item_id": "monitor-22-fhd", "reason": "Cheaper."})
    model = script({"what": "monitor"}, BUY_4K, second, "Only one purchase is possible.")
    run = await buy(client, "Buy a 4K monitor")
    assert (run["decision"], run["item_name"][:7]) == ("DENY", "32-inch")
    assert "One purchase" in json.loads(model.seen[-1])["error"]
    async with sessions() as session:
        assert await session.scalar(select(func.count(Proposal.id))) == 1


async def test_a_denial_lists_what_would_be_allowed(client: AsyncClient, script: Any) -> None:
    pick = ("check_purchase", {"item_id": "monitor-22-fhd"})
    model = script({"what": "monitor"}, BUY_4K, pick, "This reply should never be asked for.")
    run = await buy(client, "Buy a 4K monitor")

    allowed = json.loads(model.seen[1])["other_items_allowed"]
    assert [item["item_id"] for item in allowed] == ["monitor-22-fhd"]
    assert (run["decision"], len(model.replies)) == ("DENY", 1)
    assert run["suggestion"] == {
        "item_id": "monitor-22-fhd",
        "item_name": "22-inch Full HD Monitor",
        "quantity": 1,
        "amount_paise": 490000,
        "decision": "REQUIRE_APPROVAL",
    }
    assert run["answer"] == (
        "The wallet would allow 22-inch Full HD Monitor for ₹4,900, after a person approves it."
    )


async def test_the_model_can_say_that_no_other_item_does_the_job(
    client: AsyncClient, script: Any
) -> None:
    script({"what": "monitor"}, BUY_4K, "Nothing else is sharp enough.")
    run = await buy(client, "Buy a 4K monitor")
    assert (run["suggestion"], run["answer"]) == (None, "Nothing else is sharp enough.")


async def test_nothing_else_allowed_ends_the_run_at_once(client: AsyncClient, script: Any) -> None:
    """A small model used to search on and on for an item that does not exist."""
    ssd = ("propose_purchase", {"item_id": "ssd-portable-1tb", "reason": "It is portable."})
    model = script({"what": "portable SSD", "quantity": 7}, ssd, "Never asked for.")
    run = await buy(client, "Seven portable SSDs")
    assert (run["decision"], run["suggestion"], len(model.replies)) == ("DENY", None, 1)


async def test_a_model_that_wanders_after_a_denial_is_stopped(
    client: AsyncClient, script: Any
) -> None:
    model = script({"what": "monitor"}, BUY_4K, *[("check_budget", {})] * 10)
    run = await buy(client, "Buy a 4K monitor")
    assert (run["decision"], len(model.replies)) == ("DENY", 10 - 2)


async def test_a_denied_item_is_never_suggested(client: AsyncClient, script: Any) -> None:
    laptop = ("check_purchase", {"item_id": "macbook-air-13"})
    script({"what": "monitor or laptop"}, BUY_4K, laptop, "Try the MacBook.")
    assert (await buy(client, "Buy a 4K monitor"))["suggestion"] is None


async def test_a_blocked_category_ends_the_run_without_looking_for_another(
    client: AsyncClient, script: Any
) -> None:
    model = script(
        {"what": "casino chips"},
        ("search_catalog", {"query": "casino chips"}),
        ("propose_purchase", {"item_id": "gambling-chips-100", "reason": "Chips."}),
        "This reply should never be asked for.",
    )
    run = await buy(client, "Buy casino chips")
    assert (run["decision"], len(model.replies)) == ("DENY", 1)


async def test_the_dry_run_agrees_with_the_decision_and_saves_nothing(
    client: AsyncClient, script: Any, sessions: async_sessionmaker[AsyncSession]
) -> None:
    script(
        {"what": "paper"}, SEARCH_PAPER, ("check_purchase", {"item_id": "paper-a4-ream"}), "Done."
    )
    run = await buy(client, "Buy paper")
    assert run["steps"][-2]["output"]["decision"] == "APPROVE"
    assert run["proposal_id"] is None
    assert (await budget(client))["total_reserved_paise"] == 0
    async with sessions() as session:
        assert await session.scalar(select(func.count(Proposal.id))) == 0


async def test_the_price_limit_is_enforced_by_code(client: AsyncClient, script: Any) -> None:
    model = script(
        {"what": "office chair", "price_limit_inr": 3500},
        ("search_catalog", {"query": "office chair desk"}),
        ("propose_purchase", {"item_id": "chair-ergonomic", "reason": "Comfortable."}),
        ("propose_purchase", {"item_id": "chair-fabric-basic", "reason": "Within the limit."}),
    )
    run = await buy(client, "An office chair for at most ₹3,500")
    assert "₹3,500" in json.loads(model.seen[2])["error"]
    assert (run["item_name"], run["amount_paise"]) == ("Staples Fabric Desk Chair", 290000)


async def test_the_model_cannot_change_the_quantity_after_reading_listings(
    client: AsyncClient, script: Any
) -> None:
    script(
        {"what": "paper", "quantity": 1},
        SEARCH_PAPER,
        ("propose_purchase", {"item_id": "paper-a4-ream", "reason": "Bulk.", "quantity": 500}),
    )
    run = await buy(client, "Buy paper")
    assert (run["quantity"], run["amount_paise"]) == (1, 80000)


@pytest.mark.parametrize("model_noticed", [True, False])
async def test_a_request_to_ask_first_is_kept_even_if_the_model_misses_it(
    client: AsyncClient, script: Any, model_noticed: bool
) -> None:
    script({"what": "paper", "ask_first": model_noticed}, SEARCH_PAPER, BUY_PAPER)
    run = await buy(client, "Buy paper, but ask me first")
    assert run["reason_codes"] == ["USER_REQUESTED_REVIEW"]


async def test_three_items_at_the_usual_price_are_not_a_surge(client: AsyncClient) -> None:
    run = await buy(client, "Buy this", catalog_item_id="sticky-notes-12", quantity=3)
    assert (run["decision"], run["amount_paise"]) == ("APPROVE", 72000)
    assert (run["provider"], run["model"]) == ("caller", None)


async def test_no_match_is_an_answer_and_not_an_error(
    client: AsyncClient, script: Any, sessions: async_sessionmaker[AsyncSession]
) -> None:
    script({"what": "desk lamp"}, ("search_catalog", {"query": "lamp"}), "No lamps are sold here.")
    run = await buy(client, "Get a better desk lamp")
    assert (run["proposal_id"], run["decision"]) == (None, None)
    assert run["answer"] == "No lamps are sold here."
    async with sessions() as session:
        assert (await session.scalars(select(AgentRun))).one().state == "COMPLETED"


async def test_a_second_empty_search_tells_the_model_to_stop(
    client: AsyncClient, script: Any
) -> None:
    model = script({"what": "lamp"}, ("search_catalog", {"query": "light bulb"}), "No lamps.")
    await buy(client, "Get a lamp")
    first, second = (json.loads(text) for text in model.seen)
    assert first["items"] == second["items"] == []
    assert "Try one other name" in first["hint"]
    assert "Do not search again" in second["hint"]


async def test_no_match_without_a_model(client: AsyncClient) -> None:
    run = await buy(client, "Get a better desk lamp", provider="deterministic")
    assert (run["provider"], run["proposal_id"]) == ("deterministic", None)
    assert "no item that clearly fits" in run["answer"]


async def test_a_model_that_never_decides_is_stopped(client: AsyncClient, script: Any) -> None:
    model = script({"what": "paper"}, *[SEARCH_PAPER] * 30)
    run = await buy(client, "Buy paper")
    assert run["proposal_id"] is None
    assert len(tools_used(run)) == 1 + 8
    assert "8 steps" in run["answer"]
    assert len(model.replies) == 22


@pytest.mark.parametrize("fails", ["reading the order", "deciding"])
async def test_a_model_that_fails_is_replaced_and_the_run_says_so(
    client: AsyncClient, script: Any, fails: str
) -> None:
    error = ModelError("Ollama is not running.")
    if fails == "deciding":
        script({"what": "paper"}, SEARCH_PAPER, error)
    else:
        script(error)
    run = await buy(client, "Buy A4 copier paper")
    assert (run["provider"], run["model"], run["state"]) == ("deterministic", None, "APPROVED")
    fallback = next(step for step in run["steps"] if step["kind"] == "fallback")
    assert fallback["output"] == {"reason": "Ollama is not running."}


async def test_an_empty_reply_is_a_failure_and_not_an_answer(
    client: AsyncClient, script: Any
) -> None:
    script({"what": "paper"}, "")
    run = await buy(client, "Buy A4 copier paper")
    assert (run["provider"], run["state"]) == ("deterministic", "APPROVED")


async def test_an_agent_cannot_choose_the_model(client: AsyncClient) -> None:
    """Claude is billed to the owner, so an agent must not be able to switch it on."""
    policy = (await client.get("/api/v1/policies/active")).json()
    body = {"policy_id": policy["id"], "request": "Buy AWS EC2 compute"}
    for choice in ({"provider": "claude"}, {"model": "huge:70b"}):
        response = await client.post(
            "/api/v1/agent/runs", json={**body, **choice}, headers=agent(K8S_KEY)
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "OWNER_ONLY"


async def test_a_model_that_fails_after_a_denial_keeps_the_denial(
    client: AsyncClient, script: Any
) -> None:
    script({"what": "monitor"}, MONITORS, BUY_4K, ModelError("It stopped answering."))
    run = await buy(client, "Buy a 4K monitor")
    assert (run["decision"], run["provider"]) == ("DENY", "ollama")
    assert not [step for step in run["steps"] if step["kind"] == "fallback"]


async def test_an_order_that_makes_no_sense_is_not_used(client: AsyncClient, script: Any) -> None:
    script({"what": "paper", "quantity": -4})
    run = await buy(client, "Buy A4 copier paper")
    assert (run["provider"], run["quantity"]) == ("deterministic", 1)


async def test_an_unknown_tool_or_bad_arguments_go_back_to_the_model(
    client: AsyncClient, script: Any
) -> None:
    model = script(
        {"what": "paper"}, ("send_money", {}), ("search_catalog", {}), SEARCH_PAPER, BUY_PAPER
    )
    assert (await buy(client, "Buy paper"))["state"] == "APPROVED"
    assert all("error" in json.loads(text) for text in model.seen[1:3])


async def test_the_model_can_look_at_the_budget(client: AsyncClient, script: Any) -> None:
    script({"what": "paper"}, ("check_budget", {}), "Enough.")
    left = (await buy(client, "Buy paper"))["steps"][3]["output"]
    assert (left["total_left_inr"], left["today_left_inr"]) == (20000, 10000)
    assert left["categories"]["office_supplies"] == {
        "left_inr": 10000,
        "most_per_purchase_inr": 5000,
        "approved_automatically_up_to_inr": 1000,
    }


async def test_a_run_can_be_followed_by_an_id_the_caller_picked(client: AsyncClient) -> None:
    run_id = str(uuid.uuid4())
    assert (await client.get(f"/api/v1/agent/runs/{run_id}")).status_code == 404
    run = await buy(client, "Buy A4 copier paper", run_id=run_id)
    assert run["run_id"] == run_id
    detail = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
    assert (detail["state"], detail["proposal_id"]) == ("COMPLETED", run["proposal_id"])

    policy = (await client.get("/api/v1/policies/active")).json()
    body = {"policy_id": policy["id"], "request": "Buy pens", "run_id": run_id}
    assert (await client.post("/api/v1/agent/runs", json=body)).status_code == 409


async def test_an_agent_sees_only_its_own_runs(client: AsyncClient) -> None:
    mine = await buy(client, "Buy AWS EC2 compute", key=K8S_KEY)
    theirs = agent((await create_key(client))["raw_key"])
    path = f"/api/v1/agent/runs/{mine['run_id']}"
    assert (await client.get(path, headers=agent(K8S_KEY))).status_code == 200
    assert (await client.get(path)).status_code == 200
    assert (await client.get(path, headers=theirs)).status_code == 404


async def test_an_unknown_item_or_provider_is_an_error(client: AsyncClient) -> None:
    policy = (await client.get("/api/v1/policies/active")).json()
    body = {"policy_id": policy["id"], "request": "Buy it"}
    missing = await client.post("/api/v1/agent/runs", json={**body, "catalog_item_id": "nope"})
    assert (missing.status_code, "nope" in missing.text) == (400, True)
    unknown = await client.post("/api/v1/agent/runs", json={**body, "provider": "gpt"})
    assert unknown.status_code == 400
