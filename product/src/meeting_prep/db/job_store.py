"""Queries for agent_jobs (DESIGN.md 12.2). A user's queries take the user ID and filter by it.

Another user's job is treated exactly like one that does not exist. The exceptions are
the worker's queries (claim, renew, set_conversation, finish, release_abandoned and
expiry across users) and ``for_grant``, which the user API uses to check a job grant
and which returns the job only to compare its HMAC. Functions return the agent's own
``Job``, never SQLAlchemy objects.
"""

from datetime import UTC, datetime, timedelta
from typing import cast

from sqlalchemy import Engine, and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from meeting_prep.agent.jobs import OPEN_STATUSES, Job, JobStatus
from meeting_prep.db.agent_store import new_id
from meeting_prep.db.tables.agent import AgentJobRow

EXPIRED_MESSAGE = "The job waited 30 minutes without starting. Submit it again."
WORKER_LOST_MESSAGE = "The job was interrupted three times. Submit it again."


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

    def expire_queued(self, user: str | None, submitted_before: datetime, now: datetime) -> None:
        """Fail jobs still queued since ``submitted_before`` or earlier (12.7).

        ``user`` None is the worker's sweep across every user, before it claims.
        """
        query = update(AgentJobRow).where(
            AgentJobRow.status == "queued", AgentJobRow.created_at <= submitted_before
        )
        if user is not None:
            query = query.where(AgentJobRow.user_id == user)
        with self._session() as session, session.begin():
            session.execute(
                query.values(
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

    # --- The worker (12.3) ---

    def release_abandoned(self, now: datetime, max_attempts: int) -> None:
        """Settle running jobs whose lease ran out and that must not be claimed again.

        A job its user cancelled is cancelled; a job out of attempts fails.
        """
        expired = (AgentJobRow.status == "running", AgentJobRow.lease_until <= now)
        with self._session() as session, session.begin():
            session.execute(
                update(AgentJobRow)
                .where(*expired, AgentJobRow.cancel_requested.is_(True))
                .values(status="cancelled", lease_until=None, finished_at=now, updated_at=now)
            )
            session.execute(
                update(AgentJobRow)
                .where(*expired, AgentJobRow.attempts >= max_attempts)
                .values(
                    status="failed",
                    error_code="worker_lost",
                    error_message=WORKER_LOST_MESSAGE,
                    lease_until=None,
                    finished_at=now,
                    updated_at=now,
                )
            )

    def claim(self, owner: str, now: datetime, lease: timedelta, max_attempts: int) -> Job | None:
        """Take the oldest claimable job with a conditional update, or None.

        Claimable: queued, or running with its lease run out, under ``max_attempts`` and
        not cancelled. If another worker's update wins, the row count is 0 and this one
        picks again.
        """
        claimable = and_(
            AgentJobRow.attempts < max_attempts,
            AgentJobRow.cancel_requested.is_(False),
            or_(
                AgentJobRow.status == "queued",
                and_(AgentJobRow.status == "running", AgentJobRow.lease_until <= now),
            ),
        )
        for _ in range(5):
            with self._session() as session, session.begin():
                job_id = session.scalar(
                    select(AgentJobRow.id)
                    .where(claimable)
                    .order_by(AgentJobRow.created_at, AgentJobRow.id)
                    .limit(1)
                )
                if job_id is None:
                    return None
                result = session.execute(
                    update(AgentJobRow)
                    .where(AgentJobRow.id == job_id, claimable)
                    .values(
                        status="running",
                        lease_owner=owner,
                        lease_until=now + lease,
                        attempts=AgentJobRow.attempts + 1,
                        started_at=func.coalesce(AgentJobRow.started_at, now),
                        updated_at=now,
                    )
                    .execution_options(synchronize_session=False)
                )
                if cast(int, getattr(result, "rowcount", 0)) == 1:
                    row = session.scalar(select(AgentJobRow).where(AgentJobRow.id == job_id))
                    assert row is not None
                    return _job(row)
        return None

    def renew(self, job_id: str, owner: str, now: datetime, lease: timedelta) -> bool | None:
        """Extend this worker's lease. Returns cancel_requested, or None if the lease is lost."""
        mine = (
            AgentJobRow.id == job_id,
            AgentJobRow.lease_owner == owner,
            AgentJobRow.status == "running",
        )
        with self._session() as session, session.begin():
            result = session.execute(
                update(AgentJobRow).where(*mine).values(lease_until=now + lease, updated_at=now)
            )
            if cast(int, getattr(result, "rowcount", 0)) != 1:
                return None
            return bool(session.scalar(select(AgentJobRow.cancel_requested).where(*mine)))

    def set_conversation(
        self, job_id: str, owner: str, conversation_id: str, now: datetime
    ) -> bool:
        return self._update_mine(job_id, owner, conversation_id=conversation_id, updated_at=now)

    def finish(
        self,
        job_id: str,
        owner: str,
        now: datetime,
        status: JobStatus,
        *,
        proposal_id: str | None = None,
        run_id: str | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> bool:
        """End this worker's job. False if it no longer holds it (another worker took it)."""
        values: dict[str, object] = {
            "status": status,
            "proposal_id": proposal_id,
            "error_code": error_code,
            "error_message": error_message,
            "lease_until": None,
            "finished_at": now,
            "updated_at": now,
        }
        if run_id is not None:
            values["run_id"] = run_id
        return self._update_mine(job_id, owner, **values)

    def for_grant(self, job_id: str) -> Job | None:
        """The job a grant names, from any user: only to recompute and compare its HMAC."""
        with self._session() as session:
            row = session.scalar(select(AgentJobRow).where(AgentJobRow.id == job_id))
            return None if row is None else _job(row)

    def _update_mine(self, job_id: str, owner: str, **values: object) -> bool:
        with self._session() as session, session.begin():
            result = session.execute(
                update(AgentJobRow)
                .where(
                    AgentJobRow.id == job_id,
                    AgentJobRow.lease_owner == owner,
                    AgentJobRow.status == "running",
                )
                .values(**values)
            )
            return cast(int, getattr(result, "rowcount", 0)) == 1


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
        lease_owner=row.lease_owner,
        lease_until=_optional(row.lease_until),
        created_at=_utc(row.created_at),
        started_at=_optional(row.started_at),
        finished_at=_optional(row.finished_at),
    )


def _utc(moment: datetime) -> datetime:
    # SQLite returns naive datetimes; every time we store is UTC.
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _optional(moment: datetime | None) -> datetime | None:
    return None if moment is None else _utc(moment)
