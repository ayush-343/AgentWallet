"""
Who can do what: the owner signs in, agents use scoped keys, and nobody else gets in.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient

from app.config import DEMO_PASSWORD, get_settings
from tests.helpers import FACILITIES_KEY, K8S_KEY, agent, buy, create_key

pytestmark = pytest.mark.usefixtures("seeded")


async def test_requests_without_credentials_are_refused(anonymous: AsyncClient) -> None:
    for method, path in [
        ("GET", "/api/v1/policies/active"),
        ("GET", "/api/v1/agent-keys"),
        ("GET", "/api/v1/proposals"),
        ("GET", "/api/v1/users/me"),
        ("GET", "/api/v1/catalog"),
        ("POST", "/api/v1/demo/reset"),
    ]:
        response = await anonymous.request(method, path)
        assert response.status_code == 401, f"{method} {path}"
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_identity_headers_do_not_grant_access(anonymous: AsyncClient) -> None:
    """These headers used to be trusted, so anyone could claim to be the owner."""
    response = await anonymous.get(
        "/api/v1/agent-keys",
        headers={
            "X-User-ID": "00000000-0000-0000-0000-000000000001",
            "X-User-Email": "admin@agentwallet.dev",
        },
    )
    assert response.status_code == 401


@pytest.mark.parametrize("header", ["Authorization", "X-Agent-Key"])
async def test_an_unknown_key_is_refused(anonymous: AsyncClient, header: str) -> None:
    value = "agw_live_not_a_real_key"
    headers = {header: f"Bearer {value}" if header == "Authorization" else value}
    response = await anonymous.get("/api/v1/policies/active", headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_AGENT_KEY"


async def test_a_revoked_key_stops_working(client: AsyncClient, anonymous: AsyncClient) -> None:
    key = await create_key(client)
    assert (await buy(anonymous, "Buy EC2 compute", key=key["raw_key"]))["state"] == "APPROVED"

    assert (await client.delete(f"/api/v1/agent-keys/{key['id']}")).status_code == 204

    response = await anonymous.get("/api/v1/policies/active", headers=agent(key["raw_key"]))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_AGENT_KEY"


async def test_an_expired_key_is_refused(client: AsyncClient, anonymous: AsyncClient) -> None:
    yesterday = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    key = await create_key(client, expires_at=yesterday)
    response = await anonymous.get("/api/v1/policies/active", headers=agent(key["raw_key"]))
    assert response.status_code == 401


async def test_a_bad_key_is_not_rescued_by_a_signed_in_session(client: AsyncClient) -> None:
    response = await client.get("/api/v1/policies/active", headers=agent("agw_live_wrong"))
    assert response.status_code == 401


async def test_an_agent_cannot_approve_its_own_purchase(
    client: AsyncClient, anonymous: AsyncClient
) -> None:
    chair = await buy(anonymous, "Order an ergonomic chair", key=FACILITIES_KEY)
    assert chair["state"] == "PENDING_APPROVAL"

    for action in ("approve", "reject"):
        response = await anonymous.post(
            f"/api/v1/proposals/{chair['proposal_id']}/{action}",
            json={"reason": "I approve myself"},
            headers=agent(FACILITIES_KEY),
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "HUMAN_REQUIRED"

    proposal = (await client.get(f"/api/v1/proposals/{chair['proposal_id']}")).json()
    assert proposal["state"] == "PENDING_APPROVAL"


async def test_an_agent_cannot_use_owner_controls(anonymous: AsyncClient) -> None:
    active = await anonymous.get("/api/v1/policies/active", headers=agent(K8S_KEY))
    policy_id = active.json()["id"]
    for method, path in [
        ("POST", "/api/v1/policies"),
        ("GET", "/api/v1/policies"),
        ("POST", f"/api/v1/policies/{policy_id}/activate"),
        ("GET", "/api/v1/agent-keys"),
        ("POST", "/api/v1/agent-keys"),
        ("DELETE", f"/api/v1/agent-keys/{policy_id}"),
        ("GET", "/api/v1/users/me"),
        ("POST", "/api/v1/payments/verify"),
        ("POST", "/api/v1/demo/reset"),
    ]:
        response = await anonymous.request(method, path, headers=agent(K8S_KEY), json={})
        assert response.status_code == 403, f"{method} {path} gave {response.status_code}"


async def test_an_agent_can_read_its_budget_and_check_out(anonymous: AsyncClient) -> None:
    headers = agent(K8S_KEY)
    policy = (await anonymous.get("/api/v1/policies/active", headers=headers)).json()
    budget = await anonymous.get(f"/api/v1/policies/{policy['id']}/budget", headers=headers)
    assert budget.json()["available_budget_paise"] == 2000000
    assert (await anonymous.get("/api/v1/catalog", headers=headers)).status_code == 200

    run = await buy(anonymous, "Buy EC2 compute", key=K8S_KEY)
    checkout = await anonymous.post(
        f"/api/v1/proposals/{run['proposal_id']}/checkout", headers=headers
    )
    assert checkout.status_code == 200


async def test_an_agent_sees_only_its_own_purchases(anonymous: AsyncClient) -> None:
    mine = await buy(anonymous, "Buy EC2 compute", key=K8S_KEY)
    other = await buy(anonymous, "Buy copier paper", key=FACILITIES_KEY)

    listed = await anonymous.get("/api/v1/proposals", headers=agent(K8S_KEY))
    assert [p["id"] for p in listed.json()] == [mine["proposal_id"]]

    for method, path in [("GET", ""), ("POST", "/checkout")]:
        response = await anonymous.request(
            method, f"/api/v1/proposals/{other['proposal_id']}{path}", headers=agent(K8S_KEY)
        )
        assert response.status_code == 404


async def test_the_owner_cannot_run_a_revoked_agent(client: AsyncClient) -> None:
    """The dashboard can act as an agent by id. A revoked one must not buy."""
    key = await create_key(client)
    await client.delete(f"/api/v1/agent-keys/{key['id']}")
    policy_id = (await client.get("/api/v1/policies/active")).json()["id"]
    response = await client.post(
        "/api/v1/agent/runs",
        json={"policy_id": policy_id, "request": "Buy EC2 compute", "agent_key_id": key["id"]},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "AGENT_KEY_INACTIVE"


async def test_key_use_is_recorded_even_for_reads(
    client: AsyncClient, anonymous: AsyncClient
) -> None:
    key = await create_key(client)
    await anonymous.get("/api/v1/policies/active", headers=agent(key["raw_key"]))
    keys = (await client.get("/api/v1/agent-keys")).json()
    assert next(k for k in keys if k["id"] == key["id"])["last_used_at"] is not None


# --- Signing in ------------------------------------------------------------------------------


async def test_sign_in_and_out(anonymous: AsyncClient) -> None:
    password = get_settings().OWNER_PASSWORD
    signed_in = await anonymous.post("/api/v1/auth/login", json={"password": password})
    assert signed_in.status_code == 200
    cookie = signed_in.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert (await anonymous.get("/api/v1/users/me")).status_code == 200

    assert (await anonymous.post("/api/v1/auth/logout")).status_code == 204
    assert (await anonymous.get("/api/v1/users/me")).status_code == 401


async def test_a_wrong_password_is_refused(anonymous: AsyncClient) -> None:
    response = await anonymous.post("/api/v1/auth/login", json={"password": "guess"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "WRONG_PASSWORD"
    assert "set-cookie" not in response.headers


async def test_a_forged_or_expired_session_is_refused(
    client: AsyncClient, anonymous: AsyncClient
) -> None:
    good = client.cookies["agentwallet_session"]
    user_id, expires, signature = good.split(".")
    later = str(int(expires) + 86400)
    for forged in (
        f"{user_id}.{later}.{signature}",
        f"{user_id}.{expires}.{'0' * len(signature)}",
        "garbage",
        "",
    ):
        response = await anonymous.get(
            "/api/v1/users/me", headers={"Cookie": f"agentwallet_session={forged}"}
        )
        assert response.status_code == 401, forged


async def test_only_the_public_demo_password_is_shown_on_the_login_screen(
    client: AsyncClient, anonymous: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def info(caller: AsyncClient) -> dict[str, Any]:
        result: dict[str, Any] = (await caller.get("/api/v1/auth/session")).json()
        return result

    private = {
        "signed_in": False,
        "demo_mode": True,
        "demo_password": None,
        "payments_simulated": True,
    }
    assert await info(anonymous) == private
    assert (await info(client))["signed_in"] is True

    monkeypatch.setattr(get_settings(), "OWNER_PASSWORD", DEMO_PASSWORD)
    assert (await info(anonymous))["demo_password"] == DEMO_PASSWORD
    monkeypatch.setattr(get_settings(), "DEMO_MODE", False)
    assert (await info(anonymous))["demo_password"] is None
    monkeypatch.setattr(get_settings(), "RAZORPAY_KEY_ID", "rzp_test_AbCdEf123456")
    assert (await info(anonymous))["payments_simulated"] is False


# --- Demo reset ------------------------------------------------------------------------------


async def test_reset_is_only_available_in_demo_mode(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await buy(client, "Buy copier paper")
    monkeypatch.setattr(get_settings(), "DEMO_MODE", False)
    refused = await client.post("/api/v1/demo/reset")
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "DEMO_MODE_OFF"
    assert len((await client.get("/api/v1/proposals")).json()) == 1

    monkeypatch.setattr(get_settings(), "DEMO_MODE", True)
    assert (await client.post("/api/v1/demo/reset")).status_code == 200
    assert (await client.get("/api/v1/proposals")).json() == []
