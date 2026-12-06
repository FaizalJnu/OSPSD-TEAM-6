"""Background agent jobs, agent side (DESIGN.md section 12). Pure: no I/O.

A job is one request a signed-in user submits to run without the interface open. It
ends with a pending proposal the user approves later, as in the chat (8.6). Part 1
stores jobs and serves their routes; the worker that runs them comes in part 2.
"""

import hashlib
import json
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
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


def request_hash(text: str, time_zone: str) -> str:
    """SHA-256 of the request's canonical JSON, to tell a repeat from another request."""
    document = {"text": text, "time_zone": time_zone}
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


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
