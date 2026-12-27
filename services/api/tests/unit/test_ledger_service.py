"""
Unit and functional tests for LedgerService reservation, release, and capture.
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.models import CatalogItem, Policy, Proposal, User
from app.domain.enums import LedgerEntryStatus, LedgerKind, PolicyStatus, ProposalState
from app.ledger import (
    InsufficientBudgetError,
    InvalidLedgerStateError,
    LedgerService,
)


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
async def test_reserve_release_capture_lifecycle(session: AsyncSession) -> None:
    user = User(email="ledger_unit@example.com", display_name="Ledger User")
    session.add(user)
    await session.flush()

    policy = Policy(
        user_id=user.id,
        name="Office Supplies",
        version=1,
        status=PolicyStatus.ACTIVE,
        purpose="office supplies",
        currency="INR",
        total_limit_paise=500000,  # ₹5,000.00
        daily_limit_paise=300000,  # ₹3,000.00
        per_transaction_limit_paise=200000,
        approval_threshold_paise=200000,
        allowed_categories=["office_supplies"],
        blocked_categories=[],
        allowed_merchant_ids=[],
        new_merchant_requires_approval=True,
        min_trust_score_auto_approve=70,
        rule_snapshot={},
    )
    session.add(policy)

    item = CatalogItem(
        id="paper-a4",
        merchant_id="merchant-1",
        merchant_name="Merchant 1",
        name="A4 Paper",
        category="office_supplies",
        amount_paise=80000,
        currency="INR",
        trust_inputs={},
    )
    session.add(item)
    await session.flush()

    from app.db.models import AgentRun

    run = AgentRun(
        user_id=user.id,
        policy_id=policy.id,
        input_text="Paper",
        provider="deterministic",
        state="CREATED",
        correlation_id="corr-lifecycle-1",
    )
    session.add(run)
    await session.flush()

    proposal = Proposal(
        run_id=run.id,
        policy_id=policy.id,
        user_id=user.id,
        catalog_item_id=item.id,
        item_snapshot={"name": "A4 Paper"},
        purpose_snapshot="office supplies",
        amount_paise=80000,
        currency="INR",
        agent_rationale="Matches request",
        state=ProposalState.APPROVED,
    )
    session.add(proposal)
    await session.flush()

    ledger_service = LedgerService(session)

    # 1. Initial State
    initial_state = await ledger_service.get_budget_state(policy.id)
    assert initial_state.total_limit_paise == 500000
    assert initial_state.total_reserved_paise == 0
    assert initial_state.total_captured_paise == 0
    assert initial_state.available_budget_paise == 500000

    # 2. Reserve ₹800 (80000 paise)
    res_entry = await ledger_service.reserve_budget(
        policy_id=policy.id,
        proposal_id=proposal.id,
        amount_paise=80000,
        correlation_id="corr-lifecycle-1",
    )
    assert res_entry.kind == LedgerKind.RESERVE
    assert res_entry.status == LedgerEntryStatus.ACTIVE

    state_after_res = await ledger_service.get_budget_state(policy.id)
    assert state_after_res.total_reserved_paise == 80000
    assert state_after_res.available_budget_paise == 420000

    # 3. Duplicate Reserve is idempotent (returns same entry, doesn't duplicate)
    duplicate_res = await ledger_service.reserve_budget(
        policy_id=policy.id,
        proposal_id=proposal.id,
        amount_paise=80000,
    )
    assert duplicate_res.id == res_entry.id
    state_dup = await ledger_service.get_budget_state(policy.id)
    assert state_dup.total_reserved_paise == 80000

    # 4. Capture Reservation upon verified payment
    cap_entry = await ledger_service.capture_reservation(
        proposal_id=proposal.id,
        amount_paise=80000,
        correlation_id="corr-lifecycle-1",
    )
    assert cap_entry.kind == LedgerKind.CAPTURE
    assert cap_entry.status == LedgerEntryStatus.CAPTURED

    state_after_cap = await ledger_service.get_budget_state(policy.id)
    assert state_after_cap.total_reserved_paise == 0
    assert state_after_cap.total_captured_paise == 80000
    assert state_after_cap.available_budget_paise == 420000


@pytest.mark.asyncio
async def test_reserve_rejection_on_insufficient_budget(session: AsyncSession) -> None:
    user = User(email="overspend@example.com", display_name="Overspend User")
    session.add(user)
    await session.flush()

    policy = Policy(
        user_id=user.id,
        name="Small Budget",
        version=1,
        status=PolicyStatus.ACTIVE,
        purpose="supplies",
        currency="INR",
        total_limit_paise=100000,  # ₹1,000.00
        daily_limit_paise=100000,
        per_transaction_limit_paise=100000,
        approval_threshold_paise=100000,
        allowed_categories=["supplies"],
        blocked_categories=[],
        allowed_merchant_ids=[],
        new_merchant_requires_approval=False,
        min_trust_score_auto_approve=70,
        rule_snapshot={},
    )
    session.add(policy)
    await session.flush()

    ledger_service = LedgerService(session)

    # Attempt to reserve ₹1,500 (150000 paise) against ₹1,000 total limit
    proposal_id = uuid.uuid4()
    with pytest.raises(InsufficientBudgetError, match="Insufficient available budget"):
        await ledger_service.reserve_budget(
            policy_id=policy.id,
            proposal_id=proposal_id,
            amount_paise=150000,
        )


@pytest.mark.asyncio
async def test_release_reservation(session: AsyncSession) -> None:
    user = User(email="release_test@example.com", display_name="Release User")
    session.add(user)
    await session.flush()

    policy = Policy(
        user_id=user.id,
        name="Office Supplies",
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
    session.add(policy)
    await session.flush()

    ledger_service = LedgerService(session)
    proposal_id = uuid.uuid4()

    # 1. Reserve ₹1,000
    await ledger_service.reserve_budget(
        policy_id=policy.id,
        proposal_id=proposal_id,
        amount_paise=100000,
    )
    state1 = await ledger_service.get_budget_state(policy.id)
    assert state1.available_budget_paise == 400000

    # 2. Release Reservation
    rel_entry = await ledger_service.release_reservation(
        proposal_id=proposal_id,
        reason="Human rejected proposal",
    )
    assert rel_entry is not None
    assert rel_entry.kind == LedgerKind.RELEASE

    state2 = await ledger_service.get_budget_state(policy.id)
    assert state2.total_reserved_paise == 0
    assert state2.available_budget_paise == 500000


@pytest.mark.asyncio
async def test_capture_without_reservation_raises(session: AsyncSession) -> None:
    ledger_service = LedgerService(session)
    unknown_id = uuid.uuid4()

    with pytest.raises(InvalidLedgerStateError, match="No budget reservation was ever made"):
        await ledger_service.capture_reservation(
            proposal_id=unknown_id,
            amount_paise=50000,
        )
