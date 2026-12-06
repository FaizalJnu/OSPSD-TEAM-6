"""The background job worker (DESIGN.md 12.3): one asyncio task in the agent process.

It runs one job at a time, and only when the chat goes first: no chat run is in flight
and the shared Groq budget fits a run now. Before each claim it expires jobs queued for
30 minutes and settles jobs whose lease ran out for good. A claim is a conditional
update with a 120-second lease; a job whose worker died is claimed again after its
lease, at most 3 attempts. The kill switch pauses claims.

While a job runs, the agent reads through the user API with the job's read-only grant
(``job_grant``), never a session. The run ends with a pending proposal the user
approves later through the existing approve endpoint; nothing here approves or
executes. Cancel is seen through the loop's CancelToken before every model and tool
call, which also renews the lease.
"""

import asyncio
import logging
from collections.abc import Mapping
from dataclasses import dataclass

from meeting_prep.agent.jobs import (
    LEASE,
    MAX_ATTEMPTS,
    QUEUE_EXPIRY,
    Job,
    JobStatus,
    grant_key,
    job_grant,
    job_grant_token,
)
from meeting_prep.agent.loop import CancelToken
from meeting_prep.agent.service import AgentService, Reply
from meeting_prep.db.agent_store import new_id

_log = logging.getLogger(__name__)
POLL_SECONDS = 5.0
_FAILED = "The job failed unexpectedly. Submit it again."
_STOPPED = {
    "max_steps": "The agent used all its steps without finishing.",
    "timeout": "The agent ran out of time.",
    "token_limit": "The agent used its whole token budget.",
    "rate_limited": "The model is busy. Submit the job again later.",
    "model_error": "The model could not be reached.",
}


@dataclass(frozen=True)
class JobOutcome:
    status: JobStatus
    proposal_id: str | None = None
    run_id: str | None = None
    error_code: str | None = None
    error_message: str | None = None


class JobCancel(CancelToken):
    """Cancelled when the user cancels the job or this worker loses its lease.

    The loop reads ``cancelled`` before every model and tool call; each read renews
    the lease, so a running job keeps it for as long as its run makes progress.
    """

    def __init__(self, service: AgentService, job_id: str, owner: str) -> None:
        super().__init__()
        self.service, self.job_id, self.owner = service, job_id, owner

    @property
    def cancelled(self) -> bool:
        if not super().cancelled:
            requested = self.service.jobs.renew(self.job_id, self.owner, self.service.now(), LEASE)
            if requested is None or requested:
                self.cancel()
        return super().cancelled


class JobWorker:
    def __init__(
        self,
        service: AgentService,
        key: bytes,
        *,
        owner: str | None = None,
        poll_seconds: float = POLL_SECONDS,
    ) -> None:
        self.service = service
        self.key = key
        self.owner = owner or new_id()
        self.poll_seconds = poll_seconds

    async def run_forever(self) -> None:
        _log.info("Background job worker %s started.", self.owner)
        while True:
            try:
                ran = await self.tick()
            except Exception:
                _log.exception("Background job worker: a pass failed.")
                ran = False
            if not ran:
                await asyncio.sleep(self.poll_seconds)

    async def tick(self) -> bool:
        """Claim and run at most one job. True if one ran."""
        service, jobs = self.service, self.service.jobs
        now = service.now()
        jobs.expire_queued(None, now - QUEUE_EXPIRY, now)
        jobs.release_abandoned(now, MAX_ATTEMPTS)
        if service.writes_paused() or service.chat_in_flight() or not service.budget_fits_a_run():
            return False
        job = jobs.claim(self.owner, now, LEASE, MAX_ATTEMPTS)
        if job is None:
            return False
        grant = job_grant_token(self.key, job.id, job.user_id, job.attempts)
        context = job_grant.set((job.user_id, grant))
        try:
            outcome = await self._run(job)
        except Exception:
            # The log names the job only: never its text or the user's data.
            _log.exception("Background job %s failed.", job.id)
            outcome = JobOutcome("failed", error_code="internal_error", error_message=_FAILED)
        finally:
            job_grant.reset(context)
        if outcome is not None:
            self._finish(job, outcome)
        return True

    async def _run(self, job: Job) -> JobOutcome | None:
        """The job's outcome, or None if this worker lost the job to another one."""
        service = self.service
        conversation_id = job.conversation_id
        if conversation_id is None:
            conversation_id = service.store.create_conversation(
                job.user_id, job.time_zone, service.now()
            ).id
            if not service.jobs.set_conversation(
                job.id, self.owner, conversation_id, service.now()
            ):
                return None
        else:
            saved = self._saved_outcome(job, conversation_id)
            if saved is not None:
                return saved
        reply = await service.run_job_turn(
            job, conversation_id, JobCancel(service, job.id, self.owner)
        )
        return _outcome(reply)

    def _saved_outcome(self, job: Job, conversation_id: str) -> JobOutcome | None:
        """An earlier attempt's run finished but the job did not: use it, never run again.

        A run saves its messages in one write at its end, so any message means it ran.
        """
        store = self.service.store
        messages = store.messages(job.user_id, conversation_id)
        if not messages:
            return None
        pending = store.pending_proposal(job.user_id, conversation_id)
        if pending is not None:
            return JobOutcome("proposed", proposal_id=pending.id)
        if any(m.role == "assistant" and m.content for m in messages):
            return JobOutcome("needs_input")
        return JobOutcome("failed", error_code="interrupted", error_message=_FAILED)

    def _finish(self, job: Job, outcome: JobOutcome) -> None:
        self.service.jobs.finish(
            job.id,
            self.owner,
            self.service.now(),
            outcome.status,
            proposal_id=outcome.proposal_id,
            run_id=outcome.run_id,
            error_code=outcome.error_code,
            error_message=outcome.error_message,
        )


def _outcome(reply: Reply) -> JobOutcome:
    pending = None if reply.proposal is None else reply.proposal.id
    if reply.stop_reason == "cancelled":
        # A proposal made before the cancel stays pending: the user may still decide.
        return JobOutcome("cancelled", proposal_id=pending, run_id=reply.run_id)
    if pending is not None:
        return JobOutcome("proposed", proposal_id=pending, run_id=reply.run_id)
    if reply.stop_reason == "completed" and reply.text:
        return JobOutcome("needs_input", run_id=reply.run_id)
    return JobOutcome(
        "failed",
        run_id=reply.run_id,
        error_code=reply.stop_reason,
        error_message=_STOPPED.get(reply.stop_reason, _FAILED),
    )


def build_worker(service: AgentService, environ: Mapping[str, str]) -> JobWorker | None:
    """The worker, or None (and a logged reason) without a usable JOB_GRANT_KEY."""
    key = grant_key(environ)
    return None if key is None else JobWorker(service, key)
