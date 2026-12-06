"""Background agent jobs, agent side (DESIGN.md section 12). Pure: no I/O.

A job is one request a signed-in user submits to run without the interface open. It
ends with a pending proposal the user approves later, as in the chat (8.6). The
worker (``agent/worker.py``) runs it; while it runs, the agent reads through the user
API with a **job grant** instead of the user's session (12.5).

A grant is ``job_<job ID>_<HMAC-SHA256(JOB_GRANT_KEY, "<job ID>:<user ID>:<attempt>")>``.
Nothing secret is stored: the user API recomputes it from the job row and accepts it
only on the three reads, only while that attempt of the job is running.
"""

import hashlib
import hmac
import json
import logging
import re
from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from meeting_prep.agent.proposals import Proposal

JobStatus = Literal["queued", "running", "proposed", "needs_input", "failed", "cancelled"]
JOB_STATUSES: tuple[JobStatus, ...] = (
    "queued",
    "running",
    "proposed",
    "needs_input",
    "failed",
    "cancelled",
)
OPEN_STATUSES: tuple[JobStatus, ...] = ("queued", "running")

# Per-user limits (12.7).
OPEN_JOBS = 3
JOBS_PER_DAY = 20
# A job still queued after this long fails as expired: the review may have passed.
QUEUE_EXPIRY = timedelta(minutes=30)
# Retry-After for the open-jobs limit: the worker starts about one job a minute (12.3).
OPEN_JOBS_RETRY_AFTER = 60
IDEMPOTENCY_KEY_LENGTH = 64
# The worker (12.3).
LEASE = timedelta(seconds=120)
MAX_ATTEMPTS = 3
GRANT_KEY_LENGTH = 32
_GRANT = re.compile(r"job_([0-9a-f]{32})_[0-9a-f]{64}")

# The (user ID, grant) of the job the worker is running in this task, if any.
job_grant: ContextVar[tuple[str, str] | None] = ContextVar("job_grant", default=None)

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Job:
    id: str
    user_id: str
    idempotency_key: str
    request_hash: str
    text: str
    time_zone: str
    status: JobStatus
    conversation_id: str | None
    proposal_id: str | None
    run_id: str | None
    error_code: str | None
    error_message: str | None
    cancel_requested: bool
    attempts: int
    lease_owner: str | None
    lease_until: datetime | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


def request_hash(text: str, time_zone: str) -> str:
    """SHA-256 of the request's canonical JSON, to tell a repeat from another request."""
    document = {"text": text, "time_zone": time_zone}
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def job_grant_token(key: bytes, job_id: str, user_id: str, attempts: int) -> str:
    """The read-only grant for one attempt of one job (12.5)."""
    message = f"{job_id}:{user_id}:{attempts}".encode()
    return f"job_{job_id}_{hmac.new(key, message, hashlib.sha256).hexdigest()}"


def grant_job_id(token: str) -> str | None:
    """The job ID a token claims to be a grant for, or None if it is not shaped like one."""
    match = _GRANT.fullmatch(token)
    return None if match is None else match.group(1)


def grant_key(environ: Mapping[str, str]) -> bytes | None:
    """JOB_GRANT_KEY, or None (with the reason logged) if it is missing or too short."""
    value = environ.get("JOB_GRANT_KEY", "")
    if len(value) < GRANT_KEY_LENGTH:
        _log.warning(
            "Background jobs are off: set JOB_GRANT_KEY to at least %d characters "
            "on the agent and the user API.",
            GRANT_KEY_LENGTH,
        )
        return None
    return value.encode()


def job_view(job: Job, proposal: Proposal | None, reply: str | None) -> dict[str, object]:
    """A job as the API shows it (12.4). ``proposal`` is read fresh, so its status is live."""
    return {
        "id": job.id,
        "status": job.status,
        "text": job.text,
        "time_zone": job.time_zone,
        "conversation_id": job.conversation_id,
        "proposal": (
            None
            if proposal is None
            else {"id": proposal.id, "proposal_hash": proposal.hash, "status": proposal.status}
        ),
        "reply": reply,
        "error": (
            None
            if job.error_code is None
            else {"code": job.error_code, "message": job.error_message or ""}
        ),
        "attempts": job.attempts,
        "created_at": job.created_at.isoformat(),
        "started_at": None if job.started_at is None else job.started_at.isoformat(),
        "finished_at": None if job.finished_at is None else job.finished_at.isoformat(),
    }
