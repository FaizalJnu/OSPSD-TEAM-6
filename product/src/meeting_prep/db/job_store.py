"""Queries for agent_jobs (DESIGN.md 12.2). Every one takes the user ID and filters by it.

Another user's job is treated exactly like one that does not exist. Functions return
the agent's own ``Job``, never SQLAlchemy objects.
"""

from datetime import UTC, datetime
from typing import cast

from sqlalchemy import Engine, and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from meeting_prep.agent.jobs import OPEN_STATUSES, Job, JobStatus
from meeting_prep.db.agent_store import new_id
from meeting_prep.db.tables.agent import AgentJobRow

EXPIRED_MESSAGE = "The job waited 30 minutes without starting. Submit it again."


class JobStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def _session(self) -> Session:
        return Session(self.engine, expire_on_commit=False)

    def create(
        self,
        user: str,
        idempotency_key: str,
        text: str,
        time_zone: str,
        request_hash: str,
        now: datetime,
    ) -> tuple[Job, bool]:
        """A new queued job, or the job this key already made (and False)."""
        row = AgentJobRow(
            id=new_id(),
            user_id=user,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            request_text=text,
            time_zone=time_zone,
            status="queued",
            cancel_requested=False,
            attempts=0,
            created_at=now,
            updated_at=now,
        )
        try:
            with self._session() as session, session.begin():
                session.add(row)
        except IntegrityError:
            # Another submit with the same key won the unique constraint.
            existing = self.by_key(user, idempotency_key)
            if existing is None:
                raise
            return existing, False
        return _job(row), True

    def by_key(self, user: str, idempotency_key: str) -> Job | None:
        with self._session() as session:
            row = session.scalar(
                select(AgentJobRow).where(
                    AgentJobRow.user_id == user, AgentJobRow.idempotency_key == idempotency_key
                )
            )
            return None if row is None else _job(row)

    def get(self, user: str, job_id: str) -> Job | None:
        with self._session() as session:
            row = session.scalar(
                select(AgentJobRow).where(AgentJobRow.id == job_id, AgentJobRow.user_id == user)
            )
            return None if row is None else _job(row)

    def page(self, user: str, status: JobStatus | None, limit: int, after: Job | None) -> list[Job]:
        """Newest first. ``after`` is the last job of the previous page."""
        query = select(AgentJobRow).where(AgentJobRow.user_id == user)
        if status is not None:
            query = query.where(AgentJobRow.status == status)
        if after is not None:
            query = query.where(
                or_(
                    AgentJobRow.created_at < after.created_at,
                    and_(AgentJobRow.created_at == after.created_at, AgentJobRow.id < after.id),
                )
            )
        query = query.order_by(AgentJobRow.created_at.desc(), AgentJobRow.id.desc()).limit(limit)
        with self._session() as session:
            return [_job(row) for row in session.scalars(query)]

    def open_count(self, user: str) -> int:
        with self._session() as session:
            count = session.scalar(
                select(func.count())
                .select_from(AgentJobRow)
                .where(AgentJobRow.user_id == user, AgentJobRow.status.in_(OPEN_STATUSES))
            )
            return int(count or 0)

    def submitted_since(self, user: str, since: datetime) -> list[datetime]:
        """When this user's jobs since ``since`` were submitted, for the limits."""
        with self._session() as session:
            times = session.scalars(
                select(AgentJobRow.created_at).where(
                    AgentJobRow.user_id == user, AgentJobRow.created_at >= since
                )
            )
            return [_utc(moment) for moment in times]

    def expire_queued(self, user: str, submitted_before: datetime, now: datetime) -> None:
        """Fail this user's jobs still queued since ``submitted_before`` or earlier (12.7)."""
        with self._session() as session, session.begin():
            session.execute(
                update(AgentJobRow)
                .where(
                    AgentJobRow.user_id == user,
                    AgentJobRow.status == "queued",
                    AgentJobRow.created_at <= submitted_before,
                )
                .values(
                    status="failed",
                    error_code="expired",
                    error_message=EXPIRED_MESSAGE,
                    finished_at=now,
                    updated_at=now,
                )
            )

    def cancel(self, user: str, job_id: str, now: datetime) -> None:
        """A queued job is cancelled now; a running one is asked to stop (12.7)."""
        with self._session() as session, session.begin():
            mine = (AgentJobRow.id == job_id, AgentJobRow.user_id == user)
            session.execute(
                update(AgentJobRow)
                .where(*mine, AgentJobRow.status == "queued")
                .values(status="cancelled", finished_at=now, updated_at=now)
            )
            session.execute(
                update(AgentJobRow)
                .where(*mine, AgentJobRow.status == "running")
                .values(cancel_requested=True, updated_at=now)
            )


def _job(row: AgentJobRow) -> Job:
    return Job(
        id=row.id,
        user_id=row.user_id,
        idempotency_key=row.idempotency_key,
        request_hash=row.request_hash,
        text=row.request_text,
        time_zone=row.time_zone,
        status=cast(JobStatus, row.status),
        conversation_id=row.conversation_id,
        proposal_id=row.proposal_id,
        run_id=row.run_id,
        error_code=row.error_code,
        error_message=row.error_message,
        cancel_requested=row.cancel_requested,
        attempts=row.attempts,
        created_at=_utc(row.created_at),
        started_at=_optional(row.started_at),
        finished_at=_optional(row.finished_at),
    )


def _utc(moment: datetime) -> datetime:
    # SQLite returns naive datetimes; every time we store is UTC.
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _optional(moment: datetime | None) -> datetime | None:
    return None if moment is None else _utc(moment)
