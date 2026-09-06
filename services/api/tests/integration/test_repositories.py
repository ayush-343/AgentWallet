"""
Integration tests for database repositories, relationships, and ledger calculations.
"""

import uuid
from datetime import date

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.models import BudgetLedgerEntry, CatalogItem, Policy, Proposal, User
from app.domain.enums import (
    ActorType,
    AggregateType,
    LedgerEntryStatus,
    LedgerKind,
    PolicyStatus,
    ProposalState,
)
from app.repositories import (
    AuditRepository,
    CatalogRepository,
    LedgerRepository,
    PolicyRepository,
    ProposalRepository,
)


@pytest.fixture
async def async_session() -> AsyncSession:
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await test_engine.dispose()


@pytest.mark.asyncio
async def test_policy_and_catalog_repositories(async_session: AsyncSession) -> None:
    user_id = uuid.uuid4()
    user = User(id=user_id, email="repo_test@example.com", display_name="Repo Tester")
    async_session.add(user)
    await async_session.flush()

    policy_repo = PolicyRepository(async_session)
    policy = Policy(
        user_id=user_id,
        name="Tech budget",
        version=1,
        status=PolicyStatus.ACTIVE,
        purpose="hardware",
        currency="INR",
        total_limit_paise=1000000,
        daily_limit_paise=500000,
        per_transaction_limit_paise=300000,
        approval_threshold_paise=200000,
        allowed_categories=["electronics"],
        blocked_categories=["gaming"],
        allowed_merchant_ids=["tech-merchant"],
        new_merchant_requires_approval=True,
        min_trust_score_auto_approve=70,
        rule_snapshot={},
    )
    await policy_repo.create(policy)

    active_policy = await policy_repo.get_active_by_user(user_id)
    assert active_policy is not None
    assert active_policy.name == "Tech budget"

    catalog_repo = CatalogRepository(async_session)
    item = CatalogItem(
        id="laptop-stand",
        merchant_id="tech-merchant",
        merchant_name="Tech Merchant",
        name="Aluminum Laptop Stand",
        category="electronics",
        amount_paise=150000,
        currency="INR",
        trust_inputs={},
    )
    await catalog_repo.create(item)

    items = await catalog_repo.list_all()
    assert len(items) == 1
    assert items[0].id == "laptop-stand"


@pytest.mark.asyncio
async def test_ledger_repository_calculations(async_session: AsyncSession) -> None:
    user_id = uuid.uuid4()
    user = User(id=user_id, email="ledger_test@example.com", display_name="Ledger Tester")
    async_session.add(user)
    await async_session.flush()

    policy_id = uuid.uuid4()
    policy = Policy(
        id=policy_id,
        user_id=user_id,
        name="Office Policy",
        version=1,
        status=PolicyStatus.ACTIVE,
        purpose="supplies",
        currency="INR",
        total_limit_paise=500000,
        daily_limit_paise=300000,
        per_transaction_limit_paise=200000,
        approval_threshold_paise=200000,
        allowed_categories=["supplies"],
        blocked_categories=[],
        allowed_merchant_ids=[],
        new_merchant_requires_approval=True,
        min_trust_score_auto_approve=70,
        rule_snapshot={},
    )
    async_session.add(policy)

    item = CatalogItem(
        id="item-1",
        merchant_id="m1",
        merchant_name="M1",
        name="Item 1",
        category="supplies",
        amount_paise=80000,
        currency="INR",
        trust_inputs={},
    )
    async_session.add(item)
    await async_session.flush()

    proposal_repo = ProposalRepository(async_session)
    from app.db.models import AgentRun

    run = AgentRun(
        user_id=user_id,
        policy_id=policy_id,
        input_text="Need paper",
        provider="deterministic",
        state="CREATED",
        correlation_id="corr-1",
    )
    async_session.add(run)
    await async_session.flush()

    proposal = Proposal(
        run_id=run.id,
        policy_id=policy_id,
        user_id=user_id,
        catalog_item_id=item.id,
        item_snapshot={"name": "Item 1"},
        purpose_snapshot="supplies",
        amount_paise=80000,
        currency="INR",
        agent_rationale="Reason",
        state=ProposalState.APPROVED,
    )
    await proposal_repo.create(proposal)

    ledger_repo = LedgerRepository(async_session)

    # 1. Add active reservation of ₹800 (80000 paise)
    res_entry = BudgetLedgerEntry(
        policy_id=policy_id,
        proposal_id=proposal.id,
        kind=LedgerKind.RESERVE,
        amount_paise=80000,
        effective_date=date.today(),
        status=LedgerEntryStatus.ACTIVE,
    )
    await ledger_repo.create(res_entry)

    summary1 = await ledger_repo.get_summary_for_policy(policy_id)
    assert summary1.total_reserved_paise == 80000
    assert summary1.total_captured_paise == 0
    assert summary1.total_committed_paise == 80000

    # 2. Complete payment -> capture ₹800, mark reserve CAPTURED
    res_entry.status = LedgerEntryStatus.CAPTURED
    cap_entry = BudgetLedgerEntry(
        policy_id=policy_id,
        proposal_id=proposal.id,
        kind=LedgerKind.CAPTURE,
        amount_paise=80000,
        effective_date=date.today(),
        status=LedgerEntryStatus.CAPTURED,
    )
    await ledger_repo.create(cap_entry)

    summary2 = await ledger_repo.get_summary_for_policy(policy_id)
    assert summary2.total_reserved_paise == 0
    assert summary2.total_captured_paise == 80000
    assert summary2.total_committed_paise == 80000


@pytest.mark.asyncio
async def test_audit_repository(async_session: AsyncSession) -> None:
    audit_repo = AuditRepository(async_session)
    proposal_id = str(uuid.uuid4())

    event1 = await audit_repo.log_event(
        aggregate_type=AggregateType.PROPOSAL,
        aggregate_id=proposal_id,
        event_type="PROPOSAL_CREATED",
        actor_type=ActorType.AGENT,
        payload={"amount_paise": 80000},
        correlation_id="corr-audit-1",
    )
    assert event1.id is not None

    events = await audit_repo.list_by_aggregate(proposal_id)
    assert len(events) == 1
    assert events[0].event_type == "PROPOSAL_CREATED"
    assert events[0].payload["amount_paise"] == 80000
