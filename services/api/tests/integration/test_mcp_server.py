"""
The MCP server's tools, against the real API.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import pytest
from httpx import AsyncClient

from app.mcp import server
from tests.helpers import FACILITIES_KEY, agent, budget

pytestmark = pytest.mark.usefixtures("seeded")

CallTool = Callable[..., Awaitable[dict[str, Any]]]


@pytest.fixture
def call_tool(anonymous: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> CallTool:
    """Call a tool the way an MCP client does. Its HTTP requests go to the app under test."""

    async def call(tool: str, **arguments: Any) -> dict[str, Any]:
        loop = asyncio.get_running_loop()

        def forward(request: httpx.Request) -> httpx.Response:
            answer = anonymous.request(
                request.method,
                request.url.raw_path.decode(),
                content=request.content,
                headers=dict(request.headers),
            )
            response = asyncio.run_coroutine_threadsafe(answer, loop).result(10)
            return httpx.Response(response.status_code, content=response.content)

        monkeypatch.setattr(
            server,
            "_client",
            lambda: httpx.Client(
                base_url="http://testserver",
                headers=agent(FACILITIES_KEY),
                transport=httpx.MockTransport(forward),
            ),
        )
        message = {
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        }
        reply = await asyncio.to_thread(server.process_json_rpc, message)
        assert reply and "result" in reply, reply
        content: dict[str, Any] = json.loads(reply["result"]["content"][0]["text"])
        return content

    return call


async def test_an_approved_purchase_comes_back_with_its_order(call_tool: CallTool) -> None:
    """This used to crash: the tool read fields the API never sent."""
    result = await call_tool("request_purchase", request="Buy copier paper")
    assert result["state"] == "APPROVED"
    assert result["checkout"]["order_id"].startswith("order_sim_")
    assert result["checkout"]["simulated"] is True
    assert result["checkout"]["amount_inr"] == 800


async def test_a_denied_purchase_has_no_order(call_tool: CallTool) -> None:
    result = await call_tool("request_purchase", request="Purchase EC2 compute")
    assert result["decision"] == "DENY"
    assert "checkout" not in result


async def test_an_agent_can_search_then_buy_exactly_that(call_tool: CallTool) -> None:
    found = await call_tool("search_catalog", query="blue pens")
    assert found["items"][0] == {
        "catalog_item_id": "pens-blue-50",
        "name": "Blue Ballpoint Pens (box of 50)",
        "description": "Medium tip, smooth writing.",
        "category": "office_supplies",
        "seller": "Staples Corporate Solutions",
        "price_inr": 350,
    }
    result = await call_tool(
        "request_purchase",
        request="Two boxes of pens for the front desk",
        catalog_item_id="pens-blue-50",
        quantity=2,
    )
    assert (result["state"], result["quantity"], result["amount_inr"]) == ("APPROVED", 2, 700)


async def test_nothing_that_fits_is_an_answer(call_tool: CallTool) -> None:
    """This used to crash on the missing proposal."""
    result = await call_tool("request_purchase", request="Get a ceiling fan")
    assert result["proposal_id"] is None
    assert "Nothing in the catalog" in result["answer"]


async def test_the_wallet_status_matches_the_dashboard(
    call_tool: CallTool, client: AsyncClient
) -> None:
    await call_tool("request_purchase", request="Buy copier paper")
    status = await call_tool("get_wallet_status")
    expected = await budget(client)
    assert status["available_inr"] == expected["available_budget_paise"] / 100
    assert status["reserved_inr"] == 800
    committed = {env["name"]: env["committed_inr"] for env in status["category_envelopes"]}
    assert committed == {
        env["name"]: env["committed_paise"] / 100 for env in expected["envelopes"].values()
    }
    assert 800 in committed.values()


@pytest.mark.parametrize(
    ("amount", "category", "fits", "limit"),
    [
        (100000, "office_supplies", True, None),
        (1000001, "hardware", False, "daily"),
        (2000001, "hardware", False, "total"),
        (1000000, "Office_Supplies", True, None),
        (600001, "cloud_compute", False, "Cloud Infrastructure & Compute envelope"),
    ],
)
async def test_the_budget_check_knows_every_limit(
    call_tool: CallTool, amount: int, category: str, fits: bool, limit: str | None
) -> None:
    result = await call_tool("check_budget", amount_paise=amount, category=category)
    assert (result["fits_budget"], result.get("limit")) == (fits, limit)


def test_a_missing_key_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AGENTWALLET_API_KEY", raising=False)
    reply = server.process_json_rpc(
        {"id": 1, "method": "tools/call", "params": {"name": "get_wallet_status"}}
    )
    assert reply and "AGENTWALLET_API_KEY" in reply["error"]["message"]


def test_the_handshake_agrees_on_a_version_and_answers_pings() -> None:
    def ask(method: str, **params: Any) -> Any:
        reply = server.process_json_rpc({"id": 1, "method": method, "params": params})
        assert reply
        return reply["result"]

    known = ask("initialize", protocolVersion="2025-06-18")
    assert known["protocolVersion"] == "2025-06-18"
    assert ask("initialize", protocolVersion="1999-01-01")["protocolVersion"] == "2025-06-18"
    assert ask("ping") == {}
    assert server.process_json_rpc({"method": "notifications/initialized"}) is None
    assert {tool["name"] for tool in ask("tools/list")["tools"]} == {
        "get_wallet_status",
        "check_budget",
        "search_catalog",
        "request_purchase",
    }
