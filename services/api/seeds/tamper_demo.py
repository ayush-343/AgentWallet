"""
Demo: change one audit record directly in the database, as an intruder would.
"Check the log" in the dashboard should then name that record. "Reset the demo" undoes it.

    npm run demo:tamper
"""

from __future__ import annotations

import sys

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import AuditEvent
from app.db.session import get_sync_db


def tamper_with_one_record(session: Session) -> AuditEvent | None:
    """Divide the amount in the newest record that has one by ten. None if no record has one."""
    newest_first = select(AuditEvent).order_by(AuditEvent.sequence.desc())
    event = next((e for e in session.scalars(newest_first) if "amount_paise" in e.payload), None)
    if event:
        forged = {**event.payload, "amount_paise": event.payload["amount_paise"] // 10}
        session.execute(update(AuditEvent).where(AuditEvent.id == event.id).values(payload=forged))
        session.commit()
    return event


def main() -> None:
    if not get_settings().DEMO_MODE:
        sys.exit("This only runs in demo mode.")
    with get_sync_db() as session:
        event = tamper_with_one_record(session)
        if event is None:
            sys.exit("No audit record has an amount yet. Make a purchase first.")
        print(f"Changed record {event.sequence} ({event.event_type}) without the audit key.")
        print("Open Audit log in the dashboard and press Check the log.")


if __name__ == "__main__":
    main()
