"""
The wallet lock. Everything that changes an owner's money or audit chain holds it.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User


async def lock_wallet(session: AsyncSession, user_id: uuid.UUID) -> None:
    """
    Make this owner's budget changes run one at a time, until the transaction ends.
    Read balances after calling this, never before. Calling it twice is harmless.
    """
    if session.get_bind().dialect.name == "sqlite":
        # SQLite has no row locks. A write that changes nothing takes its database-wide
        # write lock, which also lasts until the transaction ends.
        await session.execute(
            update(User)
            .where(User.id == user_id)
            .values(updated_at=User.updated_at)
            .execution_options(synchronize_session=False)
        )
    else:
        # FOR NO KEY UPDATE. Inserting a run or proposal already holds a shared key lock on
        # this row, so a plain FOR UPDATE makes concurrent purchases deadlock on each other.
        await session.execute(
            select(User.id).where(User.id == user_id).with_for_update(key_share=True)
        )
