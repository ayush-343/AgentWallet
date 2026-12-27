"""
Tamper-evident audit log.

Each owner has one chain. A record's hash is an HMAC over its contents and the hash before it,
so nobody can change, remove or add a record without AUDIT_SECRET_KEY. The owner's row keeps the
latest hash, so removing the newest records shows too. What it cannot catch is someone who also
rewinds that row to an earlier hash: for that, compare `head_hash` with a copy kept elsewhere.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import exists, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.base import utc_now
from app.db.models import AuditEvent, User
from app.domain.enums import ActorType, AggregateType
from app.repositories.wallet_repo import lock_wallet


@dataclass(frozen=True)
class ChainProblem:
    kind: Literal["ALTERED", "MISSING", "UNSIGNED"]
    sequence: int | None
    message: str


@dataclass(frozen=True)
class ChainReport:
    """`count` is how many records checked out before the first problem."""

    valid: bool
    count: int
    head_hash: str
    problem: ChainProblem | None


def _sign(event: AuditEvent) -> str:
    contents = {
        "id": str(event.id),
        "user_id": str(event.user_id),
        "sequence": event.sequence,
        "prev_hash": event.prev_hash,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "event_type": event.event_type,
        "actor_type": event.actor_type,
        "actor_id": event.actor_id,
        "correlation_id": event.correlation_id,
        "payload": event.payload,
        "created_at": event.created_at.isoformat(),
    }
    message = json.dumps(contents, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(get_settings().AUDIT_SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def log_event(
        self,
        user_id: uuid.UUID,
        aggregate_type: AggregateType,
        aggregate_id: str,
        event_type: str,
        actor_type: ActorType | str,
        payload: dict[str, Any],
        actor_id: str | None = None,
        correlation_id: str | None = None,
    ) -> AuditEvent:
        """
        Add a record to the end of this owner's chain, in the same transaction as the change it
        describes. Holds the wallet lock until that ends, so two records never share a place.
        """
        await lock_wallet(self.session, user_id)
        end = await self.session.execute(
            select(User.audit_sequence, User.audit_head_hash).where(User.id == user_id)
        )
        sequence, head_hash = end.one()
        event = AuditEvent(
            id=uuid.uuid4(),
            user_id=user_id,
            sequence=sequence + 1,
            prev_hash=head_hash,
            aggregate_type=str(aggregate_type),
            aggregate_id=aggregate_id,
            event_type=event_type,
            actor_type=str(actor_type),
            actor_id=actor_id,
            correlation_id=correlation_id,
            # Exactly what will be read back, or the hash would not match later.
            payload=json.loads(json.dumps(payload)),
            created_at=utc_now(),
        )
        event.hash = _sign(event)
        self.session.add(event)
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(
                audit_sequence=event.sequence,
                audit_head_hash=event.hash,
                updated_at=User.updated_at,
            )
            .execution_options(synchronize_session=False)
        )
        await self.session.flush()
        return event

    async def get_timeline(self, user_id: uuid.UUID, proposal_id: str) -> Sequence[AuditEvent]:
        """Every record about one purchase, oldest first."""
        events = await self.session.scalars(
            select(AuditEvent)
            .where(
                AuditEvent.user_id == user_id,
                (AuditEvent.aggregate_id == proposal_id)
                | (AuditEvent.payload["proposal_id"].as_string() == proposal_id),
            )
            .order_by(AuditEvent.sequence)
        )
        return events.all()

    async def verify(self, user_id: uuid.UUID) -> ChainReport:
        """Recompute every hash in this owner's chain and stop at the first that is wrong."""
        # So that no record is added between reading the end of the chain and reading the chain.
        await lock_wallet(self.session, user_id)
        end = await self.session.execute(
            select(User.audit_sequence, User.audit_head_hash).where(User.id == user_id)
        )
        length, head_hash = end.one()

        count, prev_hash = 0, ""
        problem: ChainProblem | None = None
        events = await self.session.stream_scalars(
            select(AuditEvent)
            .where(AuditEvent.user_id == user_id, AuditEvent.sequence.is_not(None))
            .order_by(AuditEvent.sequence)
            .execution_options(yield_per=500, populate_existing=True)
        )
        async for event in events:
            place = count + 1
            if event.sequence != place:
                problem = ChainProblem("MISSING", place, f"Record {place} is missing.")
            elif event.prev_hash != prev_hash or not hmac.compare_digest(
                event.hash or "", _sign(event)
            ):
                problem = ChainProblem(
                    "ALTERED", place, f"Record {place} ({event.event_type}) was changed."
                )
            if problem:
                break
            count, prev_hash = place, event.hash or ""
        await events.close()

        if not problem and count < length:
            problem = ChainProblem(
                "MISSING",
                count + 1,
                f"The log should have {length} records, but it ends at {count}.",
            )
        if not problem and (count, prev_hash) != (length, head_hash):
            problem = ChainProblem("ALTERED", count, "The stored end of the log was changed.")
        if not problem and await self.session.scalar(
            select(exists().where(AuditEvent.user_id == user_id, AuditEvent.sequence.is_(None)))
        ):
            problem = ChainProblem("UNSIGNED", None, "A record was added without a signature.")
        return ChainReport(problem is None, count, head_hash, problem)
