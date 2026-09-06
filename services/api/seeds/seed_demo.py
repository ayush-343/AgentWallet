"""
Seed script for populating the clean production-ready catalog and initial base configuration.
Idempotent: safe to run multiple times.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import (
    AgentApiKey,
    CatalogItem,
    CategoryEnvelope,
    Policy,
    User,
)
from app.db.session import get_sync_db, sync_engine
from app.domain.enums import PolicyStatus
from app.repositories.agent_key_repo import hash_api_key

logger = logging.getLogger("seed_demo")

DEMO_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEMO_POLICY_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")

DEMO_CATALOG_ITEMS = [
    {
        "id": "aws-compute-credit",
        "merchant_id": "aws-cloud-india",
        "merchant_name": "Amazon Web Services India Private Limited",
        "name": "AWS EC2 On-Demand Compute Quota (c6i.2xlarge)",
        "category": "cloud_compute",
        "amount_paise": 150000,  # ₹1,500.00
        "currency": "INR",
        "trust_inputs": {
            "is_new_merchant": False,
            "is_verified_merchant": True,
            "is_high_risk_category": False,
            "is_price_outlier": False,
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
            "is_new_merchant": False,
            "is_verified_merchant": True,
            "is_high_risk_category": False,
            "is_price_outlier": False,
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
            "is_new_merchant": False,
            "is_verified_merchant": True,
            "is_high_risk_category": False,
            "is_price_outlier": False,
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
            "is_new_merchant": False,
            "is_verified_merchant": True,
            "is_high_risk_category": False,
            "is_price_outlier": False,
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
            "is_new_merchant": False,
            "is_verified_merchant": True,
            "is_high_risk_category": False,
            "is_price_outlier": False,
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
            "is_new_merchant": True,
            "is_verified_merchant": False,
            "is_high_risk_category": True,
            "is_price_outlier": False,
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
            "is_new_merchant": False,
            "is_verified_merchant": True,
            "is_high_risk_category": False,
            "is_price_outlier": False,
        },
    },
]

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
        "allocated_paise": 500000,  # ₹5,000.00
        "recurring_period": "MONTHLY",
        "per_tx_limit_paise": 500000,  # ₹5,000.00
        "auto_approve_threshold_paise": 100000,  # ₹1,000.00
    },
]

DEMO_AGENT_KEYS = [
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


def seed_demo_data(session: Session) -> dict[str, Any]:
    """Populate clean enterprise catalog items, initial baseline policy, envelopes, and agent keys with clean 0-spend state."""
    Base.metadata.create_all(sync_engine)

    # 1. User
    user = session.get(User, DEMO_USER_ID)
    if not user:
        user = User(
            id=DEMO_USER_ID,
            email="admin@agentwallet.dev",
            display_name="Corporate FinOps Controller",
        )
        session.add(user)
        session.flush()
        logger.info("Created user: %s (%s)", user.display_name, user.id)

    # 2. Policy: Enterprise Autonomous FinOps Policy
    policy = session.get(Policy, DEMO_POLICY_ID)
    if not policy:
        policy = Policy(
            id=DEMO_POLICY_ID,
            user_id=DEMO_USER_ID,
            name="Enterprise Autonomous FinOps Policy v2.1",
            version=1,
            status=PolicyStatus.ACTIVE,
            purpose="cloud infrastructure compute, generative ai api inference, saas tooling, and workstation equipment",
            currency="INR",
            total_limit_paise=1500000,  # ₹15,000.00
            daily_limit_paise=1000000,  # ₹10,000.00
            per_transaction_limit_paise=500000,  # ₹5,000.00
            approval_threshold_paise=200000,  # ₹2,000.00
            allowed_categories=["cloud_compute", "saas_subscriptions", "office_supplies", "developer_tools", "hardware"],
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
                "total_limit_paise": 1500000,
                "daily_limit_paise": 1000000,
                "allowed_categories": ["cloud_compute", "saas_subscriptions", "office_supplies"],
                "allowed_merchants": ["Amazon Web Services", "OpenAI", "Anthropic", "Staples", "Steelcase"],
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

    # 4. Catalog Items
    for item_data in DEMO_CATALOG_ITEMS:
        item = session.get(CatalogItem, item_data["id"])
        if not item:
            item = CatalogItem(
                id=item_data["id"],
                merchant_id=item_data["merchant_id"],
                merchant_name=item_data["merchant_name"],
                name=item_data["name"],
                category=item_data["category"],
                amount_paise=item_data["amount_paise"],
                currency=item_data["currency"],
                trust_inputs=item_data["trust_inputs"],
            )
            session.add(item)

    session.commit()
    return {
        "user_id": str(DEMO_USER_ID),
        "policy_id": str(DEMO_POLICY_ID),
        "catalog_count": len(DEMO_CATALOG_ITEMS),
        "envelope_count": len(DEMO_ENVELOPES),
    }


async def async_seed_demo_data(session: AsyncSession) -> dict[str, Any]:
    """Populate clean enterprise catalog items, initial baseline policy, envelopes, and agent keys asynchronously."""
    # 1. User
    user = await session.get(User, DEMO_USER_ID)
    if not user:
        user = User(
            id=DEMO_USER_ID,
            email="admin@agentwallet.dev",
            display_name="Corporate FinOps Controller",
        )
        session.add(user)
        await session.flush()

    # 2. Policy: Enterprise Autonomous FinOps Policy
    policy = await session.get(Policy, DEMO_POLICY_ID)
    if not policy:
        policy = Policy(
            id=DEMO_POLICY_ID,
            user_id=DEMO_USER_ID,
            name="Enterprise Autonomous FinOps Policy v2.1",
            version=1,
            status=PolicyStatus.ACTIVE,
            purpose="cloud infrastructure compute, generative ai api inference, saas tooling, and workstation equipment",
            currency="INR",
            total_limit_paise=1500000,  # ₹15,000.00
            daily_limit_paise=1000000,  # ₹10,000.00
            per_transaction_limit_paise=500000,  # ₹5,000.00
            approval_threshold_paise=200000,  # ₹2,000.00
            allowed_categories=["cloud_compute", "saas_subscriptions", "office_supplies", "developer_tools", "hardware"],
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
                "total_limit_paise": 1500000,
                "daily_limit_paise": 1000000,
                "allowed_categories": ["cloud_compute", "saas_subscriptions", "office_supplies"],
                "allowed_merchants": ["Amazon Web Services", "OpenAI", "Anthropic", "Staples", "Steelcase"],
            },
        )
        session.add(policy)
        await session.flush()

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
        await session.flush()

    # 3. Agent Keys
    for key_data in DEMO_AGENT_KEYS:
        k_hash = hash_api_key(key_data["raw_key"])
        stmt = select(AgentApiKey).where(AgentApiKey.key_hash == k_hash)
        res = await session.execute(stmt)
        existing_key = res.scalar_one_or_none()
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
            await session.flush()

    # 4. Catalog Items
    for item_data in DEMO_CATALOG_ITEMS:
        item = await session.get(CatalogItem, item_data["id"])
        if not item:
            item = CatalogItem(
                id=item_data["id"],
                merchant_id=item_data["merchant_id"],
                merchant_name=item_data["merchant_name"],
                name=item_data["name"],
                category=item_data["category"],
                amount_paise=item_data["amount_paise"],
                currency=item_data["currency"],
                trust_inputs=item_data["trust_inputs"],
            )
            session.add(item)

    await session.commit()
    return {
        "user_id": str(DEMO_USER_ID),
        "policy_id": str(DEMO_POLICY_ID),
        "catalog_count": len(DEMO_CATALOG_ITEMS),
        "envelope_count": len(DEMO_ENVELOPES),
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    session = get_sync_db()
    try:
        results = seed_demo_data(session)
        logger.info("Clean enterprise baseline initialized: %s", results)
    finally:
        session.close()


if __name__ == "__main__":
    main()
