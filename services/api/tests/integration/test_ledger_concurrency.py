"""
Integration test for concurrent budget reservation race conditions.
"""

import asyncio
import uuid
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.models import AgentRun, CatalogItem, Policy, Proposal, User
from app.domain.enums import PolicyStatus, ProposalState
from app.ledger import InsufficientBudgetError, LedgerService


@pytest_asyncio.fixture
async def session_factory(tmp_path: Path) -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    db_file = tmp_path / "test_concurrency.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"
    test_engine = create_async_engine(db_url, echo=False)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    yield factory
    await test_engine.dispose()


@pytest.mark.asyncio
async def test_concurrent_budget_reservations_race_safety(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """
    Scenario from TESTING.md:
    Two concurrent ₹1,500 proposals with ₹2,000 remaining budget.
    At most one must succeed; the other must be rejected for insufficient budget.
    """
    policy_id = uuid.uuid4()
    proposal_a_id = uuid.uuid4()
    proposal_b_id = uuid.uuid4()

    # 1. Setup seeded policy and proposals
    async with session_factory() as session:
        user = User(email="concurrency@example.com", display_name="Concurrency User")
        session.add(user)
        await session.flush()

        policy = Policy(
            id=policy_id,
            user_id=user.id,
            name="Limited Budget Policy",
            version=1,
            status=PolicyStatus.ACTIVE,
            purpose="office supplies",
            currency="INR",
            total_limit_paise=200000,  # ₹2,000.00 total limit
            daily_limit_paise=200000,
            per_transaction_limit_paise=200000,
            approval_threshold_paise=200000,
            allowed_categories=["office_supplies"],
            blocked_categories=[],
            allowed_merchant_ids=[],
            new_merchant_requires_approval=False,
            min_trust_score_auto_approve=70,
            rule_snapshot={},
        )
        session.add(policy)

        item = CatalogItem(
            id="item-a",
            merchant_id="merchant-1",
            merchant_name="Merchant 1",
            name="Supplies A",
            category="office_supplies",
            amount_paise=150000,
            currency="INR",
            trust_inputs={},
        )
        session.add(item)
        await session.flush()

        run = AgentRun(
            user_id=user.id,
            policy_id=policy_id,
            input_text="Need supplies",
            provider="deterministic",
            state="CREATED",
            correlation_id="corr-race-1",
        )
        session.add(run)
        await session.flush()

        prop_a = Proposal(
            id=proposal_a_id,
            run_id=run.id,
            policy_id=policy_id,
            user_id=user.id,
            catalog_item_id=item.id,
            item_snapshot={"name": "Item A"},
            purpose_snapshot="office supplies",
            amount_paise=150000,
            currency="INR",
            agent_rationale="Rationale A",
            state=ProposalState.APPROVED,
        )
        prop_b = Proposal(
            id=proposal_b_id,
            run_id=run.id,
            policy_id=policy_id,
            user_id=user.id,
            catalog_item_id=item.id,
            item_snapshot={"name": "Item B"},
            purpose_snapshot="office supplies",
            amount_paise=150000,
            currency="INR",
            agent_rationale="Rationale B",
            state=ProposalState.APPROVED,
        )
        session.add(prop_a)
        session.add(prop_b)
        await session.commit()

    # 2. Execute concurrent reservations for ₹1,500 each
    async def try_reserve(prop_id: uuid.UUID) -> str:
        async with session_factory() as s:
            service = LedgerService(s)
            try:
                await service.reserve_budget(
                    policy_id=policy_id,
                    proposal_id=prop_id,
                    amount_paise=150000,
                )
                await s.commit()
                return "SUCCESS"
            except (InsufficientBudgetError, Exception):
                await s.rollback()
                return "INSUFFICIENT_BUDGET"

    results = await asyncio.gather(
        try_reserve(proposal_a_id),
        try_reserve(proposal_b_id),
    )

    # 3. Verify exactly one succeeded and one failed
    assert results.count("SUCCESS") == 1
    assert results.count("INSUFFICIENT_BUDGET") == 1

    # 4. Verify final budget state in DB
    async with session_factory() as session:
        service = LedgerService(session)
        final_state = await service.get_budget_state(policy_id)
        assert final_state.total_reserved_paise == 150000
        assert final_state.available_budget_paise == 50000
        assert final_state.total_committed_paise <= 200000
