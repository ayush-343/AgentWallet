"""
Seed script for populating the clean production-ready catalog and initial base configuration.
Idempotent: safe to run multiple times.
"""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.migrate import run_migrations
from app.db.models import (
    AgentApiKey,
    CatalogItem,
    CategoryEnvelope,
    Policy,
    PricePoint,
    User,
)
from app.db.session import get_sync_db
from app.domain import clock
from app.domain.enums import PolicyStatus
from app.repositories.agent_key_repo import hash_api_key
from app.repositories.price_repo import HISTORY_DAYS

logger = logging.getLogger("seed_demo")

DEMO_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEMO_POLICY_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")

DEMO_CATALOG_ITEMS: list[dict[str, Any]] = [
    {
        "id": "aws-compute-credit",
        "merchant_id": "aws-cloud-india",
        "merchant_name": "Amazon Web Services India Private Limited",
        "name": "AWS EC2 On-Demand Compute Quota (c6i.2xlarge)",
        "category": "cloud_compute",
        "amount_paise": 150000,  # ₹1,500.00
        "currency": "INR",
        "trust_inputs": {
            "is_verified_merchant": True,
            "is_high_risk_category": False,
        },
    },
    {
        "id": "aws-gpu-burst",
        "merchant_id": "aws-cloud-india",
        "merchant_name": "Amazon Web Services India Private Limited",
        "name": "AWS EC2 GPU Burst Hours (g5.xlarge)",
        "category": "cloud_compute",
        "amount_paise": 180000,  # ₹1,800.00, but usually ₹1,250.00: see DEMO_USUAL_PRICES
        "currency": "INR",
        "trust_inputs": {
            "is_verified_merchant": True,
            "is_high_risk_category": False,
        },
    },
    {
        "id": "openai-api-credits",
        "merchant_id": "openai-platform",
        "merchant_name": "OpenAI OpCo, LLC",
        "name": "OpenAI API GPT-4o Model Inference Quota",
        "category": "saas_subscriptions",
        "amount_paise": 70000,  # ₹700.00
        "currency": "INR",
        "trust_inputs": {
            "is_verified_merchant": True,
            "is_high_risk_category": False,
        },
    },
    {
        "id": "anthropic-claude-quota",
        "merchant_id": "anthropic-api",
        "merchant_name": "Anthropic PBC",
        "name": "Claude 3.5 Sonnet Tier 4 Compute Quota",
        "category": "saas_subscriptions",
        "amount_paise": 240000,  # ₹2,400.00
        "currency": "INR",
        "trust_inputs": {
            "is_verified_merchant": True,
            "is_high_risk_category": False,
        },
    },
    {
        "id": "paper-a4-ream",
        "merchant_id": "staples-corporate",
        "merchant_name": "Staples Corporate Solutions",
        "name": "HP Multi-Purpose Recycled Paper (Box of 5 Reams)",
        "category": "office_supplies",
        "amount_paise": 80000,  # ₹800.00
        "currency": "INR",
        "trust_inputs": {
            "is_verified_merchant": True,
            "is_high_risk_category": False,
        },
    },
    {
        "id": "chair-ergonomic",
        "merchant_id": "steelcase-workplace",
        "merchant_name": "Steelcase Commercial Workplace Solutions",
        "name": "Steelcase Ergonomic Lumbar Support Office Chair",
        "category": "office_supplies",
        "amount_paise": 450000,  # ₹4,500.00
        "currency": "INR",
        "trust_inputs": {
            "is_verified_merchant": True,
            "is_high_risk_category": False,
        },
    },
    {
        "id": "gambling-chips-100",
        "merchant_id": "vegas-casino-resort",
        "merchant_name": "Grand Casino & Gaming Resort",
        "name": "VIP Poker Chips Set & Gaming Tokens",
        "category": "gambling",
        "amount_paise": 100000,  # ₹1,000.00
        "currency": "INR",
        "trust_inputs": {
            "is_verified_merchant": False,
            "is_high_risk_category": True,
        },
    },
    {
        "id": "monitor-4k-pro",
        "merchant_id": "apple-india",
        "merchant_name": "Apple India Private Limited",
        "name": "32-inch 4K UHD Pro Developer Display",
        "category": "hardware",
        "amount_paise": 2800000,  # ₹28,000.00
        "currency": "INR",
        "trust_inputs": {
            "is_verified_merchant": True,
            "is_high_risk_category": False,
        },
    },
]

# Sample price history: one price a week for 12 weeks, a few percent either side of the usual
# price. Every item is at its usual price today, except the ones listed here.
DEMO_USUAL_PRICES = {"aws-gpu-burst": 125000}
WEEKLY_VARIATION_PERCENT = (0, -2, 1, 3, -1, 0, 2, -3, 0, 1, -1, 0)

DEMO_ENVELOPES = [
    {
        "category_code": "cloud_compute",
        "name": "Cloud Infrastructure & Compute",
        "allocated_paise": 600000,  # ₹6,000.00
        "recurring_period": "MONTHLY",
        "per_tx_limit_paise": 400000,  # ₹4,000.00
        "auto_approve_threshold_paise": 200000,  # ₹2,000.00
    },
    {
        "category_code": "saas_subscriptions",
        "name": "SaaS & Generative AI APIs",
        "allocated_paise": 400000,  # ₹4,000.00
        "recurring_period": "MONTHLY",
        "per_tx_limit_paise": 250000,  # ₹2,500.00
        "auto_approve_threshold_paise": 100000,  # ₹1,000.00
    },
    {
        "category_code": "office_supplies",
        "name": "Workplace & Facilities Operations",
        "allocated_paise": 1000000,  # ₹10,000.00
        "recurring_period": "MONTHLY",
        "per_tx_limit_paise": 500000,  # ₹5,000.00
        "auto_approve_threshold_paise": 100000,  # ₹1,000.00
    },
]

DEMO_AGENT_KEYS: list[dict[str, Any]] = [
    {
        "name": "Kubernetes Cluster Auto-Scaler Bot",
        "raw_key": "agw_live_k8s_autoscaler_prod_token_9f8e7d6c5b4a3",
        "key_prefix": "agw_live_k8s_autoscaler...",
        "allowed_categories": ["cloud_compute", "developer_tools"],
        "max_tx_amount_paise": 400000,
    },
    {
        "name": "FinOps AI Inference Dispatcher",
        "raw_key": "agw_live_finops_inference_prod_token_8a7b6c5d4e3f2",
        "key_prefix": "agw_live_finops_infer...",
        "allowed_categories": ["saas_subscriptions"],
        "max_tx_amount_paise": 250000,
    },
    {
        "name": "Facilities Procurement Assistant",
        "raw_key": "agw_live_facilities_ops_prod_token_1a2b3c4d5e6f7",
        "key_prefix": "agw_live_facilities_ops...",
        "allowed_categories": ["office_supplies"],
        "max_tx_amount_paise": 500000,
    },
]


def ensure_owner(session: Session) -> None:
    """The one person who can sign in to the dashboard."""
    if not session.get(User, DEMO_USER_ID):
        session.add(
            User(
                id=DEMO_USER_ID,
                email="admin@agentwallet.dev",
                display_name="Corporate FinOps Controller",
            )
        )
        session.flush()


def seed_catalog(session: Session) -> None:
    for item_data in DEMO_CATALOG_ITEMS:
        if not session.get(CatalogItem, item_data["id"]):
            session.add(CatalogItem(**item_data))
    session.flush()
    _seed_price_history(session)


def _seed_price_history(session: Session) -> None:
    """Give each item that has no recent history a sample one, ending last week."""
    today = clock.today()
    recent = select(PricePoint.catalog_item_id).where(
        PricePoint.observed_on >= today - timedelta(days=HISTORY_DAYS)
    )
    has_history = set(session.scalars(recent))
    for item in DEMO_CATALOG_ITEMS:
        if item["id"] in has_history:
            continue
        usual = DEMO_USUAL_PRICES.get(item["id"], item["amount_paise"])
        for weeks_ago, percent in enumerate(WEEKLY_VARIATION_PERCENT, start=1):
            session.add(
                PricePoint(
                    catalog_item_id=item["id"],
                    observed_on=today - timedelta(weeks=weeks_ago),
                    amount_paise=usual * (100 + percent) // 100,
                )
            )
    session.flush()


def seed_demo_data(session: Session) -> dict[str, Any]:
    """Create the demo owner, policy, envelopes, agent keys and catalog. Safe to run twice."""
    # 1. Owner
    ensure_owner(session)

    # 2. Policy: Enterprise Autonomous FinOps Policy
    policy = session.get(Policy, DEMO_POLICY_ID)
    if not policy:
        policy = Policy(
            id=DEMO_POLICY_ID,
            user_id=DEMO_USER_ID,
            name="Enterprise Autonomous FinOps Policy v2.1",
            version=1,
            status=PolicyStatus.ACTIVE,
            purpose=(
                "cloud infrastructure compute, generative ai api inference, "
                "saas tooling, and workstation equipment"
            ),
            currency="INR",
            total_limit_paise=2000000,  # ₹20,000.00
            daily_limit_paise=1000000,  # ₹10,000.00
            per_transaction_limit_paise=500000,  # ₹5,000.00
            approval_threshold_paise=200000,  # ₹2,000.00
            allowed_categories=[
                "cloud_compute",
                "saas_subscriptions",
                "office_supplies",
                "developer_tools",
                "hardware",
            ],
            blocked_categories=["gambling", "crypto", "adult", "speculative_assets"],
            allowed_merchant_ids=[
                "aws-cloud-india",
                "openai-platform",
                "anthropic-api",
                "staples-corporate",
                "steelcase-workplace",
                "apple-india",
            ],
            new_merchant_requires_approval=True,
            min_trust_score_auto_approve=75,
            rule_snapshot={
                "name": "Enterprise Autonomous FinOps Policy v2.1",
                "total_limit_paise": 2000000,
                "daily_limit_paise": 1000000,
                "allowed_categories": ["cloud_compute", "saas_subscriptions", "office_supplies"],
                "allowed_merchants": [
                    "Amazon Web Services",
                    "OpenAI",
                    "Anthropic",
                    "Staples",
                    "Steelcase",
                ],
            },
        )
        session.add(policy)
        session.flush()

        for env_data in DEMO_ENVELOPES:
            env = CategoryEnvelope(
                policy_id=policy.id,
                category_code=env_data["category_code"],
                name=env_data["name"],
                allocated_paise=env_data["allocated_paise"],
                recurring_period=env_data["recurring_period"],
                per_tx_limit_paise=env_data["per_tx_limit_paise"],
                auto_approve_threshold_paise=env_data["auto_approve_threshold_paise"],
                is_active=True,
            )
            session.add(env)
        session.flush()
        logger.info("Created policy: %s with %d envelopes", policy.name, len(DEMO_ENVELOPES))

    # 3. Agent Keys
    for key_data in DEMO_AGENT_KEYS:
        k_hash = hash_api_key(key_data["raw_key"])
        existing_key = session.query(AgentApiKey).filter_by(key_hash=k_hash).first()
        if not existing_key:
            existing_key = AgentApiKey(
                user_id=DEMO_USER_ID,
                name=key_data["name"],
                key_prefix=key_data["key_prefix"],
                key_hash=k_hash,
                allowed_categories=key_data["allowed_categories"],
                max_tx_amount_paise=key_data["max_tx_amount_paise"],
                is_active=True,
            )
            session.add(existing_key)
            session.flush()

    # 4. Catalog
    seed_catalog(session)

    session.commit()
    return {
        "user_id": str(DEMO_USER_ID),
        "policy_id": str(DEMO_POLICY_ID),
        "catalog_count": len(DEMO_CATALOG_ITEMS),
        "envelope_count": len(DEMO_ENVELOPES),
    }


async def async_seed_startup(session: AsyncSession) -> None:
    """The shop catalog is always there. The demo wallet and its public keys only in demo mode."""
    if get_settings().DEMO_MODE:
        await async_seed_demo_data(session)
    else:
        await session.run_sync(seed_catalog)
        await session.commit()


async def async_seed_demo_data(session: AsyncSession) -> dict[str, Any]:
    """Async entry point for the API. Same data and rules as `seed_demo_data`."""
    return await session.run_sync(seed_demo_data)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    run_migrations()
    session = get_sync_db()
    try:
        results = seed_demo_data(session)
        logger.info("Clean enterprise baseline initialized: %s", results)
    finally:
        session.close()


if __name__ == "__main__":
    main()
