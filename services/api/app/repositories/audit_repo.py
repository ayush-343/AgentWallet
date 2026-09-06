"""
Repository for append-only AuditEvent records.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditEvent
from app.domain.enums import ActorType, AggregateType
from app.repositories.base import BaseRepository


class AuditRepository(BaseRepository[AuditEvent]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(AuditEvent, session)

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
        agg_type_str = (
            aggregate_type.value
            if isinstance(aggregate_type, AggregateType)
            else str(aggregate_type)
        )
        actor_type_str = actor_type.value if isinstance(actor_type, ActorType) else str(actor_type)

        event = AuditEvent(
            aggregate_type=agg_type_str,
            aggregate_id=aggregate_id,
            event_type=event_type,
            actor_type=actor_type_str,
            actor_id=actor_id,
            correlation_id=correlation_id,
            payload=payload,
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def list_by_aggregate(self, aggregate_id: str) -> Sequence[AuditEvent]:
        stmt = select(AuditEvent).order_by(AuditEvent.created_at.asc())
        result = await self.session.execute(stmt)
        all_events = result.scalars().all()
        matching = [
            e
            for e in all_events
            if e.aggregate_id == str(aggregate_id)
            or (
                isinstance(e.payload, dict)
                and str(e.payload.get("proposal_id")) == str(aggregate_id)
            )
        ]
        return matching

    async def list_by_correlation(self, correlation_id: str) -> Sequence[AuditEvent]:
        stmt = (
            select(AuditEvent)
            .where(AuditEvent.correlation_id == correlation_id)
            .order_by(AuditEvent.created_at.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
