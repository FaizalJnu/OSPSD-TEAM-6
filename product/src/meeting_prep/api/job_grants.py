"""Checks a background job's read-only grant in the user API (DESIGN.md 12.5).

A grant is accepted only on the three reads the agent uses (``build_user_app`` wires
it there and nowhere else), only while its attempt of the job is running with an
unexpired lease, and only for that job's user. Nothing secret is stored: the HMAC is
recomputed from the job row with JOB_GRANT_KEY.
"""

import hmac
from collections.abc import Callable
from datetime import datetime

from meeting_prep.agent.jobs import grant_job_id, job_grant_token
from meeting_prep.api.sign_in import Principal
from meeting_prep.db.identity_store import User
from meeting_prep.db.job_store import JobStore


class JobGrants:
    def __init__(self, jobs: JobStore, key: bytes, *, clock: Callable[[], datetime]) -> None:
        self.jobs, self.key, self.clock = jobs, key, clock

    def principal(self, token: str) -> Principal | None:
        """The job's user, if ``token`` is the current grant of a running job; else None."""
        job_id = grant_job_id(token)
        if job_id is None:
            return None
        job = self.jobs.for_grant(job_id)
        if (
            job is None
            or job.status != "running"
            or job.lease_until is None
            or job.lease_until <= self.clock()
        ):
            return None
        expected = job_grant_token(self.key, job.id, job.user_id, job.attempts)
        if not hmac.compare_digest(expected.encode(), token.encode()):
            return None
        # A grant carries the user ID only; the reads use nothing else.
        return Principal(User(job.user_id, ""), token)
