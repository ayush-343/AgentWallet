"""
Immutable Audit Service for recording and querying aggregate timelines.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditEvent
from app.domain.enums import ActorType, AggregateType
from app.repositories.audit_repo import AuditRepository


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AuditRepository(session)

    async def log_event(
        self,
        aggregate_type: AggregateType | str,
        aggregate_id: str,
        event_type: str,
        actor_type: ActorType | str,
        payload: dict[str, Any],
        actor_id: str | None = None,
        correlation_id: str | None = None,
    ) -> AuditEvent:
        """Record an append-only immutable audit event."""
        return await self.repo.log_event(
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            event_type=event_type,
            actor_type=actor_type,
            payload=payload,
            actor_id=actor_id,
            correlation_id=correlation_id,
        )

    async def get_timeline(self, aggregate_id: str) -> Sequence[AuditEvent]:
        """Fetch chronological audit trail for a proposal or aggregate."""
        return await self.repo.list_by_aggregate(aggregate_id)

    async def get_correlation_trail(self, correlation_id: str) -> Sequence[AuditEvent]:
        """Fetch chronological audit trail for a request/run correlation ID."""
        return await self.repo.list_by_correlation(correlation_id)
