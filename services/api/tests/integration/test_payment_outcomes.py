"""
Payments that fail, arrive late, arrive twice, or are only simulated.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import partial

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.db.models import BudgetLedgerEntry
from app.ledger.service import LedgerService
from app.middleware.security import expire_stale_reservations_task
from app.payment import adapter as adapter_module
from tests.helpers import (
    FACILITIES_KEY,
    agent,
    budget,
    buy,
    checkout,
    edit_policy,
    event_types,
    pay,
    proposal,
    webhook,
)

pytestmark = pytest.mark.usefixtures("seeded")

PAPER = 80000


async def approved_paper(client: AsyncClient) -> str:
    run = await buy(client, "Buy copier paper")
    assert run["state"] == "APPROVED"
    paper_id: str = run["proposal_id"]
    return paper_id


async def let_the_hold_expire(sessions: async_sessionmaker[AsyncSession]) -> None:
    async with sessions() as session:
        an_hour_ago = datetime.now(UTC) - timedelta(hours=1)
        await session.execute(update(BudgetLedgerEntry).values(created_at=an_hour_ago))
        await session.commit()
    assert await expire_stale_reservations_task(sessions) == 1


async def test_a_failed_payment_gives_the_money_back(client: AsyncClient) -> None:
    paper = await approved_paper(client)
    order = await checkout(client, paper)
    assert (await budget(client))["total_reserved_paise"] == PAPER

    assert (await webhook(client, "payment.failed", order)).status_code == 200

    assert (await proposal(client, paper))["state"] == "PAYMENT_FAILED"
    after = await budget(client)
    assert after["total_reserved_paise"] == 0
    assert after["daily_spent_paise"] == 0


async def test_a_failed_payment_can_be_retried_on_the_same_order(client: AsyncClient) -> None:
    """A Razorpay order can be paid only once, so reusing it rules out paying twice."""
    paper = await approved_paper(client)
    first = await checkout(client, paper)
    await webhook(client, "payment.failed", first)

    second = await checkout(client, paper)
    assert second["order_id"] == first["order_id"]
    assert (await budget(client))["total_reserved_paise"] == PAPER

    await pay(client, paper)
    assert (await budget(client))["total_captured_paise"] == PAPER


async def test_a_retry_is_refused_if_the_money_is_gone(client: AsyncClient) -> None:
    paper = await approved_paper(client)
    await webhook(client, "payment.failed", await checkout(client, paper))
    await edit_policy(client, total_limit_paise=50000, envelopes=[])

    response = await client.post(f"/api/v1/proposals/{paper}/checkout")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INSUFFICIENT_BUDGET"
    assert (await proposal(client, paper))["state"] == "PAYMENT_FAILED"


async def test_a_payment_after_the_hold_expired_is_still_recorded(
    client: AsyncClient, sessions: async_sessionmaker[AsyncSession]
) -> None:
    """The customer has paid. Ignoring it would make the balance a lie."""
    paper = await approved_paper(client)
    order = await checkout(client, paper)
    await let_the_hold_expire(sessions)
    assert (await proposal(client, paper))["state"] == "EXPIRED"
    assert (await budget(client))["total_committed_paise"] == 0

    assert (await webhook(client, "payment.captured", order)).status_code == 200

    assert (await proposal(client, paper))["state"] == "PAID"
    after = await budget(client)
    assert after["total_captured_paise"] == after["daily_spent_paise"] == PAPER
    assert "LATE_PAYMENT" in await event_types(client, paper)


async def test_a_late_payment_that_breaks_the_budget_is_flagged(
    client: AsyncClient, sessions: async_sessionmaker[AsyncSession]
) -> None:
    paper = await approved_paper(client)
    order = await checkout(client, paper)
    await let_the_hold_expire(sessions)
    await edit_policy(client, total_limit_paise=50000, envelopes=[])

    await webhook(client, "payment.captured", order)

    after = await budget(client)
    assert after["total_captured_paise"] == PAPER
    assert after["available_budget_paise"] == 0
    events = (await client.get(f"/api/v1/proposals/{paper}/audit")).json()
    late = next(e for e in events if e["event_type"] == "LATE_PAYMENT")
    assert "₹500.00" in late["payload"]["over_budget"]


async def test_browser_and_webhook_confirming_the_same_payment_spend_once(
    client: AsyncClient,
) -> None:
    paper = await approved_paper(client)
    order = await checkout(client, paper)
    await pay(client, paper)
    assert (await webhook(client, "payment.captured", order)).status_code == 200
    assert (await budget(client))["total_captured_paise"] == PAPER


async def test_a_failure_notice_cannot_undo_a_paid_purchase(client: AsyncClient) -> None:
    """Webhooks can arrive out of order: a failed first try, reported after the second worked."""
    paper = await approved_paper(client)
    order = await checkout(client, paper)
    await pay(client, paper)
    await webhook(client, "payment.failed", order)
    assert (await proposal(client, paper))["state"] == "PAID"
    assert (await budget(client))["total_captured_paise"] == PAPER


async def test_a_webhook_that_fails_is_retried_not_forgotten(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Errors used to be swallowed and the event marked processed, so the payment was lost."""
    paper = await approved_paper(client)
    order = await checkout(client, paper)

    async def broken(*_: object, **__: object) -> None:
        raise RuntimeError("database went away")

    with monkeypatch.context() as patch:
        patch.setattr(LedgerService, "capture_reservation", broken)
        assert (await webhook(client, "payment.captured", order)).status_code == 500
    assert (await proposal(client, paper))["state"] == "CHECKOUT_CREATED"

    retried = await webhook(client, "payment.captured", order)
    assert retried.json()["status"] == "processed"
    assert (await proposal(client, paper))["state"] == "PAID"


async def test_a_webhook_for_an_order_we_never_made_is_ignored(client: AsyncClient) -> None:
    stranger = {"order_id": "order_from_another_app", "amount_paise": 100}
    response = await webhook(client, "payment.captured", stranger)
    assert (response.status_code, response.json()["status"]) == (200, "ignored")


async def test_a_payment_of_the_wrong_amount_does_not_count_as_paid(client: AsyncClient) -> None:
    paper = await approved_paper(client)
    order = await checkout(client, paper)
    response = await webhook(client, "payment.captured", order, amount=100)
    assert response.json()["status"] == "ignored"
    assert (await proposal(client, paper))["state"] == "CHECKOUT_CREATED"
    assert "PAYMENT_AMOUNT_MISMATCH" in await event_types(client, paper)


@pytest.mark.parametrize("secret", ["replace_me", "your_webhook_secret_here"])
async def test_webhooks_signed_with_the_published_secret_are_refused(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, secret: str
) -> None:
    """The default secret is in the public repo, so anyone could mark a purchase as paid."""
    paper = await approved_paper(client)
    order = await checkout(client, paper)
    monkeypatch.setattr(get_settings(), "RAZORPAY_WEBHOOK_SECRET", secret)
    assert (await webhook(client, "payment.captured", order)).status_code == 400
    assert (await proposal(client, paper))["state"] == "CHECKOUT_CREATED"


# --- Simulated and real Razorpay -------------------------------------------------------------


async def test_without_razorpay_keys_a_payment_is_simulated_and_says_so(
    client: AsyncClient,
) -> None:
    paper = await approved_paper(client)
    order = await checkout(client, paper)
    assert order["simulated"] is True

    path = f"/api/v1/proposals/{paper}/simulate-payment"
    failed = await client.post(path, json={"outcome": "failure"})
    assert failed.json()["state"] == "PAYMENT_FAILED"
    assert (await budget(client))["total_reserved_paise"] == 0

    await checkout(client, paper)
    paid = (await client.post(path, json={"outcome": "success"})).json()
    assert paid["state"] == "PAID"
    assert paid["payment"]["simulated"] is True
    assert (await budget(client))["total_captured_paise"] == PAPER


async def test_an_agent_cannot_simulate_its_own_payment(
    client: AsyncClient, anonymous: AsyncClient
) -> None:
    paper = (await buy(anonymous, "Buy copier paper", key=FACILITIES_KEY))["proposal_id"]
    await checkout(client, paper)
    response = await anonymous.post(
        f"/api/v1/proposals/{paper}/simulate-payment",
        json={"outcome": "success"},
        headers=agent(FACILITIES_KEY),
    )
    assert response.status_code == 403


def razorpay_answers(monkeypatch: pytest.MonkeyPatch, status: int, body: dict[str, object]) -> None:
    """Use real-looking keys, with the network replaced by a fixed answer."""
    monkeypatch.setattr(get_settings(), "RAZORPAY_KEY_ID", "rzp_test_AbCdEf123456")
    transport = httpx.MockTransport(lambda _: httpx.Response(status, json=body))
    monkeypatch.setattr(
        adapter_module.httpx, "AsyncClient", partial(httpx.AsyncClient, transport=transport)
    )


async def test_with_real_keys_a_razorpay_error_is_reported_not_faked(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    paper = await approved_paper(client)
    razorpay_answers(monkeypatch, 401, {"error": {"description": "Authentication failed"}})

    response = await client.post(f"/api/v1/proposals/{paper}/checkout")

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "PAYMENT_PROVIDER_ERROR"
    assert "Authentication failed" in response.json()["error"]["message"]
    assert (await proposal(client, paper))["state"] == "APPROVED"


async def test_with_real_keys_payments_cannot_be_simulated(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    paper = await approved_paper(client)
    order = {"id": "order_Real1", "amount": PAPER, "currency": "INR", "receipt": "r"}
    razorpay_answers(monkeypatch, 200, {**order, "status": "created", "notes": []})

    created = await checkout(client, paper)
    assert (created["order_id"], created["simulated"]) == ("order_Real1", False)

    response = await client.post(
        f"/api/v1/proposals/{paper}/simulate-payment", json={"outcome": "success"}
    )
    assert response.status_code == 409
    assert (await proposal(client, paper))["state"] == "CHECKOUT_CREATED"
