"""
Policy Service handling versioned policy CRUD, activations, and audit logging.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.models import CategoryEnvelope, Policy
from app.domain.enums import ActorType, AggregateType, PolicyStatus
from app.repositories.policy_repo import PolicyRepository
from app.repositories.wallet_repo import lock_wallet
from app.schemas.policy import PolicyCreate


class PolicyService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = PolicyRepository(session)
        self.audit_service = AuditService(session)

    async def get_by_id(self, policy_id: uuid.UUID, user_id: uuid.UUID) -> Policy | None:
        return await self.repo.get_by_id_and_user(policy_id, user_id)

    async def get_active_policy(self, user_id: uuid.UUID) -> Policy | None:
        return await self.repo.get_active_by_user(user_id)

    async def list_policies(self, user_id: uuid.UUID) -> Sequence[Policy]:
        return await self.repo.list_by_user(user_id)

    async def create_policy(self, user_id: uuid.UUID, policy_in: PolicyCreate) -> Policy:
        """Create a new policy version with immutable rule snapshot."""
        await lock_wallet(self.session, user_id)
        # Find latest version for user
        stmt = (
            select(Policy).where(Policy.user_id == user_id).order_by(Policy.version.desc()).limit(1)
        )
        result = await self.session.execute(stmt)
        latest_policy = result.scalar_one_or_none()
        next_version = (latest_policy.version + 1) if latest_policy else 1

        rule_snapshot = {
            "name": policy_in.name,
            "version": next_version,
            "purpose": policy_in.purpose,
            "currency": policy_in.currency,
            "total_limit_paise": policy_in.total_limit_paise,
            "daily_limit_paise": policy_in.daily_limit_paise,
            "per_transaction_limit_paise": policy_in.per_transaction_limit_paise,
            "approval_threshold_paise": policy_in.approval_threshold_paise,
            "allowed_categories": policy_in.allowed_categories,
            "blocked_categories": policy_in.blocked_categories,
            "allowed_merchant_ids": policy_in.allowed_merchant_ids,
            "new_merchant_requires_approval": policy_in.new_merchant_requires_approval,
            "min_trust_score_auto_approve": policy_in.min_trust_score_auto_approve,
        }

        # If no active policy exists, make this active; otherwise ACTIVE if explicitly set
        policy = Policy(
            user_id=user_id,
            name=policy_in.name,
            version=next_version,
            status=PolicyStatus.ACTIVE,
            purpose=policy_in.purpose,
            currency=policy_in.currency,
            total_limit_paise=policy_in.total_limit_paise,
            daily_limit_paise=policy_in.daily_limit_paise,
            per_transaction_limit_paise=policy_in.per_transaction_limit_paise,
            approval_threshold_paise=policy_in.approval_threshold_paise,
            allowed_categories=policy_in.allowed_categories,
            blocked_categories=policy_in.blocked_categories,
            allowed_merchant_ids=policy_in.allowed_merchant_ids,
            new_merchant_requires_approval=policy_in.new_merchant_requires_approval,
            min_trust_score_auto_approve=policy_in.min_trust_score_auto_approve,
            rule_snapshot=rule_snapshot,
            expires_at=policy_in.expires_at,
        )

        await self._archive_active(user_id)

        if policy_in.envelopes:
            for env_in in policy_in.envelopes:
                env = CategoryEnvelope(
                    policy_id=policy.id,
                    category_code=env_in.category_code,
                    name=env_in.name,
                    allocated_paise=env_in.allocated_paise,
                    recurring_period=env_in.recurring_period,
                    per_tx_limit_paise=env_in.per_tx_limit_paise,
                    auto_approve_threshold_paise=env_in.auto_approve_threshold_paise,
                    is_active=env_in.is_active,
                )
                policy.envelopes.append(env)

        await self.repo.create(policy)

        # Emit audit event
        await self.audit_service.log_event(
            user_id=user_id,
            aggregate_type=AggregateType.POLICY,
            aggregate_id=str(policy.id),
            event_type="POLICY_CREATED",
            actor_type=ActorType.USER,
            actor_id=str(user_id),
            payload={
                "policy_id": str(policy.id),
                "version": policy.version,
                "name": policy.name,
                "total_limit_paise": policy.total_limit_paise,
                "per_tx_limit_paise": policy.per_transaction_limit_paise,
                "status": policy.status,
            },
        )

        return policy

    async def _archive_active(self, user_id: uuid.UUID) -> None:
        for policy in await self.repo.list_by_user(user_id):
            if policy.status == PolicyStatus.ACTIVE:
                policy.status = PolicyStatus.ARCHIVED

    async def activate_policy(self, policy_id: uuid.UUID, user_id: uuid.UUID) -> Policy:
        """Activate a specific policy version and archive other active versions."""
        await lock_wallet(self.session, user_id)
        target_policy = await self.repo.get_by_id_and_user(policy_id, user_id)
        if not target_policy:
            raise ValueError(f"Policy {policy_id} not found or not owned by user.")

        await self._archive_active(user_id)
        target_policy.status = PolicyStatus.ACTIVE
        await self.session.flush()

        await self.audit_service.log_event(
            user_id=user_id,
            aggregate_type=AggregateType.POLICY,
            aggregate_id=str(target_policy.id),
            event_type="POLICY_ACTIVATED",
            actor_type=ActorType.USER,
            actor_id=str(user_id),
            payload={
                "policy_id": str(target_policy.id),
                "version": target_policy.version,
                "status": target_policy.status,
            },
        )

        return target_policy
