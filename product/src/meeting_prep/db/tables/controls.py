"""Operator controls that every service reads on each request, such as the kill switch.

One row per control, keyed by name. The only control so far is ``writes``: when
``paused`` is true, no new agent run starts and no provider write is sent
(``meeting_prep.db.control_store``). A row that does not exist means the control is
off, so a fresh database allows writes.
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from meeting_prep.db.base import Base


class ServiceControlRow(Base):
    __tablename__ = "service_controls"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    paused: Mapped[bool] = mapped_column(Boolean)
    # Why and by whom, for the runbook and the status command. Never a credential.
    reason: Mapped[str] = mapped_column(String(200))
    changed_by: Mapped[str] = mapped_column(String(120))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
