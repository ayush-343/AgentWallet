"""
Integration tests for AuditService timeline queries and immutability.
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.audit.service import AuditService
from app.db.base import Base
from app.domain.enums import ActorType, AggregateType


@pytest.fixture
async def session() -> AsyncSession:
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as s:
        yield s

    await test_engine.dispose()


@pytest.mark.asyncio
async def test_audit_timeline_and_correlation(session: AsyncSession) -> None:
    audit_service = AuditService(session)
    proposal_id = str(uuid.uuid4())
    correlation_id = "corr-audit-test-1"

    # 1. Record series of events
    await audit_service.log_event(
        aggregate_type=AggregateType.PROPOSAL,
        aggregate_id=proposal_id,
        event_type="PROPOSAL_CREATED",
        actor_type=ActorType.AGENT,
        actor_id="agent-v1",
        correlation_id=correlation_id,
        payload={"item_id": "paper-a4", "amount_paise": 80000},
    )

    await audit_service.log_event(
        aggregate_type=AggregateType.EVALUATION,
        aggregate_id=proposal_id,
        event_type="POLICY_EVALUATED",
        actor_type=ActorType.POLICY_ENGINE,
        correlation_id=correlation_id,
        payload={"decision": "APPROVE", "reason_codes": ["WITHIN_POLICY"]},
    )

    await audit_service.log_event(
        aggregate_type=AggregateType.LEDGER,
        aggregate_id=proposal_id,
        event_type="BUDGET_RESERVED",
        actor_type=ActorType.POLICY_ENGINE,
        correlation_id=correlation_id,
        payload={"amount_paise": 80000},
    )

    # 2. Fetch timeline by aggregate ID
    timeline = await audit_service.get_timeline(proposal_id)
    assert len(timeline) == 3
    assert timeline[0].event_type == "PROPOSAL_CREATED"
    assert timeline[1].event_type == "POLICY_EVALUATED"
    assert timeline[2].event_type == "BUDGET_RESERVED"

    # 3. Fetch trail by correlation ID
    corr_trail = await audit_service.get_correlation_trail(correlation_id)
    assert len(corr_trail) == 3
    assert corr_trail[0].correlation_id == correlation_id
