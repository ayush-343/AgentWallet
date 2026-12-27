"""
The audit log is tamper-evident: changing, removing or adding a record behind the app's back
shows up when the chain is verified.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.providers.deterministic import DeterministicLLMProvider
from app.db.models import AgentRun, AuditEvent
from seeds.seed_demo import DEMO_USER_ID
from seeds.tamper_demo import tamper_with_one_record
from tests.helpers import FACILITIES_KEY, agent, buy, create_key, edit_policy, pay

pytestmark = pytest.mark.usefixtures("seeded")

Sessions = async_sessionmaker[AsyncSession]


async def verify(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/audit/verify")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


async def run_sql(sessions: Sessions, *statements: Any) -> None:
    """Change the database the way an intruder would, without going through the app."""
    async with sessions() as session:
        for statement in statements:
            await session.execute(statement.execution_options(synchronize_session=False))
        await session.commit()


@pytest.fixture
async def history(client: AsyncClient) -> str:
    """One paid purchase, which leaves at least five records. Returns its id."""
    paper: str = (await buy(client, "Buy copier paper"))["proposal_id"]
    await pay(client, paper)
    return paper


async def test_every_kind_of_change_joins_one_unbroken_chain(
    client: AsyncClient, sessions: Sessions, history: str
) -> None:
    await create_key(client)
    await edit_policy(client, name="Tighter")
    chair = (await buy(client, "Buy an ergonomic chair"))["proposal_id"]
    await client.post(f"/api/v1/proposals/{chair}/reject", json={})

    async with sessions() as session:
        events = (await session.scalars(select(AuditEvent).order_by(AuditEvent.sequence))).all()
    assert [e.sequence for e in events] == list(range(1, len(events) + 1))
    assert all(b.prev_hash == a.hash for a, b in zip(events, events[1:], strict=False))
    assert {
        "RUN_CREATED",
        "PAYMENT_VERIFIED",
        "AGENT_KEY_CREATED",
        "POLICY_CREATED",
        "PROPOSAL_REJECTED",
    } <= {e.event_type for e in events}

    result = await verify(client)
    assert (result["valid"], result["count"], result["problem"]) == (True, len(events), None)
    assert result["head_hash"] == events[-1].hash


async def test_an_empty_chain_is_valid(client: AsyncClient) -> None:
    result = await verify(client)
    assert (result["valid"], result["count"]) == (True, 0)


@pytest.mark.parametrize(
    "change",
    [
        {"payload": {"amount_paise": 1}},
        {"event_type": "BUDGET_RELEASED"},
        {"actor_id": "somebody-else"},
        {"actor_type": "USER"},
        {"aggregate_id": "another-record"},
        {"correlation_id": "corr-other"},
        {"created_at": datetime(2020, 1, 1, tzinfo=UTC)},
        {"prev_hash": "0" * 64},
    ],
    ids=lambda change: next(iter(change)),
)
async def test_editing_any_field_is_caught(
    client: AsyncClient, sessions: Sessions, history: str, change: dict[str, Any]
) -> None:
    await run_sql(sessions, update(AuditEvent).where(AuditEvent.sequence == 3).values(**change))
    result = await verify(client)
    assert result["valid"] is False
    assert (result["problem"]["kind"], result["problem"]["sequence"]) == ("ALTERED", 3)


async def test_recomputing_the_hash_without_the_key_does_not_help(
    client: AsyncClient, sessions: Sessions, history: str
) -> None:
    forged = hashlib.sha256(b"a plausible looking hash").hexdigest()
    await run_sql(
        sessions,
        update(AuditEvent)
        .where(AuditEvent.sequence == 3)
        .values(payload={"amount_paise": 1}, hash=forged),
        update(AuditEvent).where(AuditEvent.sequence == 4).values(prev_hash=forged),
    )
    assert (await verify(client))["problem"]["sequence"] == 3


async def test_deleting_a_record_is_caught(
    client: AsyncClient, sessions: Sessions, history: str
) -> None:
    await run_sql(sessions, delete(AuditEvent).where(AuditEvent.sequence == 2))
    problem = (await verify(client))["problem"]
    assert (problem["kind"], problem["sequence"]) == ("MISSING", 2)


async def test_deleting_the_newest_record_is_caught(
    client: AsyncClient, sessions: Sessions, history: str
) -> None:
    """A chain alone cannot show this. The owner's row remembers where the chain ended."""
    last = (await verify(client))["count"]
    await run_sql(sessions, delete(AuditEvent).where(AuditEvent.sequence == last))
    problem = (await verify(client))["problem"]
    assert (problem["kind"], problem["sequence"]) == ("MISSING", last)


async def test_deleting_the_whole_log_is_caught(
    client: AsyncClient, sessions: Sessions, history: str
) -> None:
    await run_sql(sessions, delete(AuditEvent))
    assert (await verify(client))["problem"]["kind"] == "MISSING"


async def test_a_record_added_by_hand_is_caught(
    client: AsyncClient, sessions: Sessions, history: str
) -> None:
    async with sessions() as session:
        session.add(
            AuditEvent(
                user_id=DEMO_USER_ID,
                aggregate_type="APPROVAL",
                aggregate_id=str(uuid.uuid4()),
                event_type="PROPOSAL_APPROVED",
                actor_type="USER",
                payload={"proposal_id": history},
            )
        )
        await session.commit()
    assert (await verify(client))["problem"]["kind"] == "UNSIGNED"


async def test_new_records_after_tampering_do_not_hide_it(
    client: AsyncClient, sessions: Sessions, history: str
) -> None:
    await run_sql(sessions, update(AuditEvent).where(AuditEvent.sequence == 2).values(actor_id="x"))
    await buy(client, "Buy copier paper")
    assert (await verify(client))["problem"]["sequence"] == 2


async def test_the_tamper_demo_is_caught(
    client: AsyncClient, sessions: Sessions, history: str
) -> None:
    async with sessions() as session:
        changed = await session.run_sync(tamper_with_one_record)
    assert changed is not None
    assert (await verify(client))["problem"]["sequence"] == changed.sequence


async def test_the_tamper_demo_has_nothing_to_do_on_an_empty_log(sessions: Sessions) -> None:
    async with sessions() as session:
        assert await session.run_sync(tamper_with_one_record) is None


async def test_only_the_owner_can_verify(anonymous: AsyncClient) -> None:
    assert (await anonymous.get("/api/v1/audit/verify")).status_code == 401
    response = await anonymous.get("/api/v1/audit/verify", headers=agent(FACILITIES_KEY))
    assert response.status_code == 403


async def test_the_timeline_holds_one_purchase_in_order(client: AsyncClient, history: str) -> None:
    await buy(client, "Buy EC2 compute")
    events = (await client.get(f"/api/v1/proposals/{history}/audit")).json()
    assert [e["event_type"] for e in events] == [
        "PROPOSAL_CREATED",
        "POLICY_EVALUATED",
        "BUDGET_RESERVED",
        "CHECKOUT_CREATED",
        "BUDGET_CAPTURED",
        "PAYMENT_VERIFIED",
    ]
    sequences = [e["sequence"] for e in events]
    assert sequences == sorted(sequences)
    assert all(len(e["hash"]) == 64 for e in events)


async def test_a_refused_approval_leaves_no_gap(client: AsyncClient) -> None:
    chair = (await buy(client, "Buy an ergonomic chair"))["proposal_id"]
    await edit_policy(client, total_limit_paise=100000, envelopes=[])
    response = await client.post(f"/api/v1/proposals/{chair}/approve", json={})
    assert response.status_code == 409
    assert (await verify(client))["valid"] is True


async def test_a_run_that_crashes_is_recorded_as_failed(
    client: AsyncClient, sessions: Sessions, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The run used to vanish with the rollback, as if nobody had asked."""

    async def crash(*_: object) -> None:
        raise RuntimeError("the model is offline")

    monkeypatch.setattr(DeterministicLLMProvider, "parse_intent", crash)
    policy = (await client.get("/api/v1/policies/active")).json()
    response = await client.post(
        "/api/v1/agent/runs", json={"policy_id": policy["id"], "request": "Buy copier paper"}
    )
    assert response.status_code == 500

    async with sessions() as session:
        run = (await session.scalars(select(AgentRun))).one()
        events = (await session.scalars(select(AuditEvent.event_type))).all()
    assert run.state == "FAILED"
    assert sorted(events) == ["RUN_CREATED", "RUN_FAILED"]
    assert (await verify(client))["valid"] is True
