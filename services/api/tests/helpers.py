"""
Short, readable steps shared by the integration tests.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from httpx import AsyncClient, Response

from app.agent.providers.base import ChatModel, Conversation, Reply, ToolCall, ToolResults
from app.config import get_settings
from seeds.burst_demo import fire_burst, leave_for_today

K8S_KEY = "agw_live_k8s_autoscaler_prod_token_9f8e7d6c5b4a3"
FACILITIES_KEY = "agw_live_facilities_ops_prod_token_1a2b3c4d5e6f7"


def agent(raw_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {raw_key}"}


async def create_key(client: AsyncClient, **overrides: Any) -> dict[str, Any]:
    body = {"name": "Test agent", "allowed_categories": ["cloud_compute"], **overrides}
    response = await client.post("/api/v1/agent-keys", json=body)
    assert response.status_code == 201, response.text
    key: dict[str, Any] = response.json()
    return key


async def buy(
    client: AsyncClient, request: str, key: str | None = None, **body: Any
) -> dict[str, Any]:
    """Ask for a purchase on the active policy, as the owner or as an agent."""
    headers = agent(key) if key else {}
    policy = await client.get("/api/v1/policies/active", headers=headers)
    assert policy.status_code == 200, policy.text
    response = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy.json()["id"], "request": request, **body},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    run: dict[str, Any] = response.json()
    return run


async def budget(client: AsyncClient) -> dict[str, Any]:
    """The active policy's balances, with envelopes keyed by category."""
    policy = (await client.get("/api/v1/policies/active")).json()
    response = await client.get(f"/api/v1/policies/{policy['id']}/budget")
    assert response.status_code == 200, response.text
    state: dict[str, Any] = response.json()
    state["envelopes"] = {e["category_code"]: e for e in state["envelopes"]}
    return state


async def edit_policy(client: AsyncClient, **changes: Any) -> dict[str, Any]:
    """Save a new version of the active policy, as the policy editor does."""
    policy = (await client.get("/api/v1/policies/active")).json()
    response = await client.post("/api/v1/policies", json={**policy, **changes})
    assert response.status_code == 201, response.text
    saved: dict[str, Any] = response.json()
    return saved


async def pay(client: AsyncClient, proposal_id: str) -> None:
    """Check out and pay."""
    await confirm(client, proposal_id, await checkout(client, proposal_id))


async def confirm(client: AsyncClient, proposal_id: str, order: dict[str, Any]) -> None:
    """Report a payment from the browser, with the signature Razorpay would have given it."""
    payment_id = f"pay_{proposal_id[:12]}"
    signature = hmac.new(
        get_settings().RAZORPAY_KEY_SECRET.encode(),
        f"{order['order_id']}|{payment_id}".encode(),
        hashlib.sha256,
    ).hexdigest()
    response = await client.post(
        "/api/v1/payments/verify",
        json={
            "proposal_id": proposal_id,
            "razorpay_payment_id": payment_id,
            "razorpay_order_id": order["order_id"],
            "razorpay_signature": signature,
        },
    )
    assert response.json().get("state") == "PAID", response.text


async def checkout(client: AsyncClient, proposal_id: str) -> dict[str, Any]:
    response = await client.post(f"/api/v1/proposals/{proposal_id}/checkout")
    assert response.status_code == 200, response.text
    order: dict[str, Any] = response.json()
    return order


async def webhook(
    client: AsyncClient, event: str, order: dict[str, Any], event_id: str = "evt_1", **payment: Any
) -> Response:
    """Deliver a signed Razorpay webhook about a payment on this order."""
    entity = {
        "id": "pay_from_webhook",
        "order_id": order["order_id"],
        "amount": order["amount_paise"],
        "currency": "INR",
        **payment,
    }
    body = json.dumps({"event": event, "payload": {"payment": {"entity": entity}}}).encode()
    signature = hmac.new(
        get_settings().RAZORPAY_WEBHOOK_SECRET.encode(), body, hashlib.sha256
    ).hexdigest()
    return await client.post(
        "/api/v1/webhooks/razorpay",
        content=body,
        headers={"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": event_id},
    )


async def proposal(client: AsyncClient, proposal_id: str) -> dict[str, Any]:
    result: dict[str, Any] = (await client.get(f"/api/v1/proposals/{proposal_id}")).json()
    return result


async def event_types(client: AsyncClient, proposal_id: str) -> list[str]:
    events = (await client.get(f"/api/v1/proposals/{proposal_id}/audit")).json()
    return [event["event_type"] for event in events]


Call = tuple[str, dict[str, Any]]


class ScriptedModel(ChatModel):
    """
    A model that answers from a script. Each reply is text, one or more tool calls, or an error.
    """

    provider = "ollama"
    model = "scripted"

    def __init__(
        self, order: dict[str, Any] | Exception, *replies: str | Call | list[Call]
    ) -> None:
        self.order = order
        self.replies: list[Any] = list(replies)
        self.seen: list[str] = []

    async def problem(self) -> str | None:
        return None

    async def extract(self, system: str, text: str, schema: dict[str, Any]) -> Reply:
        if isinstance(self.order, Exception):
            raise self.order
        blank = {"quantity": 1, "price_limit_inr": None, "limit_is_per_item": False}
        return Reply(json.dumps({**blank, "ask_first": False, **self.order}), [], 100, 20)

    def start(
        self, system: str, text: str, tools: list[dict[str, Any]], done: ToolResults
    ) -> Conversation:
        self.seen += [result for _, result in done]
        return _ScriptedConversation(self)


class _ScriptedConversation(Conversation):
    def __init__(self, script: ScriptedModel) -> None:
        self.script = script

    async def ask(self) -> Reply:
        reply = self.script.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, str):
            return Reply(reply, [], 200, 30)
        calls = reply if isinstance(reply, list) else [reply]
        return Reply("", [ToolCall(f"call_{i}", *call) for i, call in enumerate(calls)], 200, 30)

    def answer(self, results: ToolResults) -> None:
        self.script.seen += [text for _, text in results]


async def assert_five_of_six_pass(client: AsyncClient) -> None:
    """The burst demo, on whichever database the test uses."""
    before = (await budget(client))["daily_spent_paise"]
    await leave_for_today(client, 500000)

    results = await fire_burst(client)

    assert [result.amount_paise for result in results] == [90000] * 6
    refused = [result for result in results if result.decision == "DENY"]
    assert len(refused) == 1
    assert [r.decision for r in results].count("APPROVE") == 5
    assert "₹500.00" in refused[0].reason
    after = await budget(client)
    assert after["daily_spent_paise"] - before == 450000
    assert after["daily_remaining_paise"] == 50000
    report = (await client.get("/api/v1/audit/verify")).json()
    assert report["valid"], report["problem"]
