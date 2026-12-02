"""The kill switch's state: one row in the shared database, read on every request.

The user API, the agent service and the review-meeting service all read it through
``ControlStore.writes_paused``, with no cache, so turning it on or off takes effect on
the next request in every process and needs no restart. It survives a restart because
it is a row, not a setting in memory. ``python -m meeting_prep.kill_switch`` changes it.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from meeting_prep.db.tables.controls import ServiceControlRow

WRITES = "writes"
REASON_LENGTH = 200
NAME_LENGTH = 120


@dataclass(frozen=True)
class WritesState:
    """Whether writes are paused, and who changed that, when and why (None if never)."""

    paused: bool
    reason: str | None = None
    changed_by: str | None = None
    changed_at: datetime | None = None


class ControlStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def writes(self) -> WritesState:
        with Session(self.engine) as session:
            row = session.get(ServiceControlRow, WRITES)
            if row is None:
                return WritesState(paused=False)
            return WritesState(row.paused, row.reason, row.changed_by, row.changed_at)

    def writes_paused(self) -> bool:
        """True while the kill switch is on. One primary-key read; never cached."""
        return self.writes().paused

    def set_writes(
        self, *, paused: bool, reason: str, changed_by: str, now: datetime
    ) -> WritesState:
        """Turn the switch on or off. Turning it on or off again just updates the note."""
        reason, changed_by = reason.strip(), changed_by.strip()
        if not 1 <= len(reason) <= REASON_LENGTH:
            raise ValueError(f"reason must be 1 to {REASON_LENGTH} characters")
        if not 1 <= len(changed_by) <= NAME_LENGTH:
            raise ValueError(f"changed_by must be 1 to {NAME_LENGTH} characters")
        with Session(self.engine, expire_on_commit=False) as session, session.begin():
            row = session.get(ServiceControlRow, WRITES)
            if row is None:
                row = ServiceControlRow(name=WRITES)
                session.add(row)
            row.paused, row.reason, row.changed_by, row.changed_at = (
                paused,
                reason,
                changed_by,
                now,
            )
        return self.writes()
