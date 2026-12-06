"""Background agent jobs, part 2: the worker and the read-only job grant (DESIGN.md 12.3, 12.5).

End to end and in-process: the agent service and its worker call the real user API
through an ASGI transport, with the scripted model and fake providers. No network,
no live model. One named test per recovery case in 12.6, plus the grant's limits.
"""

import asyncio
import json
import logging
from datetime import timedelta
from typing import Any

import httpx2
import pytest
from calendar_contract import CalendarError
from calendar_contract import ErrorCode as CalendarCode
from fastapi.testclient import TestClient
from issue_tracker_contract import ErrorCode, ServiceError
from sqlalchemy import func, select

from meeting_prep.adapters.calendar import EventCalendarAdapter
from meeting_prep.adapters.tracker import IssueTrackerAdapter
from meeting_prep.agent.app import create_app, forward_credentials
from meeting_prep.agent.http_api import HttpApiClient
from meeting_prep.agent.jobs import LEASE, job_grant_token
from meeting_prep.agent.model import ScriptedCall, ScriptedModel, ScriptStep
from meeting_prep.agent.service import AgentService
from meeting_prep.agent.worker import JobWorker, build_worker
from meeting_prep.api.job_grants import JobGrants
from meeting_prep.api.providers import UserProviders, build_user_providers
from meeting_prep.api.sign_in import SessionAuth
from meeting_prep.api.user_api import build_user_app
from meeting_prep.db import create_engine_for, upgrade
from meeting_prep.db.agent_store import AgentStore
from meeting_prep.db.identity_store import IdentityStore
from meeting_prep.db.job_store import JobStore
from meeting_prep.db.tables.agent import AgentRun, ProposalRow
from meeting_prep.fakes import FakeCalendar
from tests.fake_adapters import FakeTaggedTracker
from tests.test_user_api import MEETING, NOW, ORIGIN, FakeIdentity, bearer

KEY = b"k" * 32
REQUEST = {"text": "Prepare the review from my open issues.", "time_zone": "UTC"}
answer, call = ScriptedModel.answer, ScriptedModel.call


def proposing() -> list[ScriptStep]:
    """One job run: read the issues through the user API, propose, answer."""
    return [
        call("list_open_issues", "{}", id="call-1"),
        call("propose_review_meeting", json.dumps(MEETING), id="call-2"),
        answer("Here is the review. Approve it to go ahead."),
    ]


class Crash(BaseException):
    """The worker's process dies: nothing after it runs."""


class World:
    """One database, the user API, the agent service with its worker, and two users."""

    def __init__(
        self,
        url: str,
        script: list[ScriptStep],
        connected: UserProviders | None = None,
    ) -> None:
        self.now = NOW
        self.engine = create_engine_for(url)
        self.identity = IdentityStore(self.engine)
        self.auth = SessionAuth(self.identity, ORIGIN, clock=lambda: self.now)
        self.proposals = AgentStore(self.engine)
        self.jobs = JobStore(self.engine)
        self.providers = build_user_providers({"USER_PROVIDERS": "fake"})
        self.grants = JobGrants(self.jobs, KEY, clock=lambda: self.now)
        self.paused = False
        providers = self.providers if connected is None else (lambda _user: connected)
        self.user_app = build_user_app(
            self.auth, FakeIdentity(), self.proposals, providers, job_grants=self.grants
        )
        api = HttpApiClient(
            ORIGIN, forward_credentials, transport=httpx2.ASGITransport(app=self.user_app)
        )
        self.model = ScriptedModel(script)
        self.service = AgentService(
            self.proposals,
            self.model,
            api,
            now=lambda: self.now,
            writes_paused=lambda: self.paused,
        )
        self.app = create_app(self.service, auth=self.auth)
        self.alice, self.alice_id = self.sign_in("alice")
        self.bob, self.bob_id = self.sign_in("bob")

    def sign_in(self, subject: str) -> tuple[str, str]:
        token = self.identity.issue(subject, f"{subject}@example.org", self.now)
        user = self.identity.session_user(token, self.now)
        assert user is not None
        return token, user.id

    def agent(self, token: str | None = None) -> TestClient:
        client = TestClient(self.app, base_url=ORIGIN)
        if token is not None:
            client.headers.update(bearer(token))
        return client

    def api(self, token: str) -> TestClient:
        return TestClient(self.user_app, base_url=ORIGIN, headers=bearer(token))

    def submit(self, key: str = "key-1", token: str | None = None) -> Any:
        return self.agent(token or self.alice).post(
            "/v1/jobs", json=REQUEST, headers={"Idempotency-Key": key}
        )

    def job(self, job_id: str, token: str | None = None) -> dict[str, Any]:
        response = self.agent(token or self.alice).get(f"/v1/jobs/{job_id}")
        assert response.status_code == 200, response.text
        body: dict[str, Any] = response.json()
        return body

    def worker(self, worker_class: type[JobWorker] = JobWorker, owner: str = "w1") -> JobWorker:
        return worker_class(self.service, KEY, owner=owner)

    def tick(self, worker: JobWorker | None = None) -> bool:
        return asyncio.run((worker or self.worker()).tick())

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)

    def count(self, table: Any) -> int:
        with self.engine.connect() as connection:
            return int(connection.scalar(select(func.count()).select_from(table)) or 0)

    def approve(self, proposal: dict[str, Any], token: str | None = None, **body: str) -> Any:
        return self.agent(token or self.alice).post(
            f"/v1/proposals/{proposal['id']}/approve",
            json={"proposal_hash": proposal["proposal_hash"], **body},
        )

    def grant_for(self, job_id: str) -> str:
        job = self.jobs.for_grant(job_id)
        assert job is not None
        return job_grant_token(KEY, job.id, job.user_id, job.attempts)


@pytest.fixture
def db_url(tmp_path) -> str:
    url = f"sqlite:///{tmp_path / 'product.sqlite3'}"
    upgrade(url)
    return url


# --- The worker runs a job to a pending proposal ---


def test_a_job_runs_once_and_ends_with_a_pending_proposal(db_url):
    world = World(db_url, proposing())
    job = world.submit().json()

    assert world.tick() is True

    done = world.job(job["id"])
    assert done["status"] == "proposed" and done["attempts"] == 1
    assert done["proposal"]["status"] == "pending"
    assert done["reply"] == "Here is the review. Approve it to go ahead."
    assert done["started_at"] == NOW.isoformat() and done["finished_at"] == NOW.isoformat()
    conversation = world.agent(world.alice).get(f"/v1/conversations/{done['conversation_id']}")
    assert conversation.json()["pending_proposal"]["id"] == done["proposal"]["id"]
    # The read went through the user API with the job's grant: no session was there.
    read = json.loads(world.model.calls[1].messages[-1].content or "")
    assert read["untrusted_data"]["content"] == {"issues": []}
    assert world.tick() is False  # nothing left to claim
    approved = world.approve(done["proposal"])
    assert approved.status_code == 200 and approved.json()["status"] == "executed"
    assert world.job(job["id"])["proposal"]["status"] == "executed"


# --- Recovery case 1 ---


def test_recovery_1_a_duplicate_submit_and_a_worker_restart_give_one_run_and_one_proposal(
    db_url,
):
    class CrashesBeforeFinishing(JobWorker):
        def _finish(self, *args: Any, **kwargs: Any) -> None:
            raise Crash

    world = World(db_url, proposing())
    job = world.submit().json()
    assert world.submit().json()["id"] == job["id"]  # the duplicate is the same job

    # Attempt 1: a worker claims the job and dies before running it.
    assert world.jobs.claim("dead", world.now, LEASE, 3) is not None
    assert world.tick() is False  # its lease still holds
    # Attempt 2: after the lease, a worker runs the agent, then dies before finishing.
    world.advance(LEASE.total_seconds())
    with pytest.raises(Crash):
        world.tick(world.worker(CrashesBeforeFinishing, owner="w2"))
    assert world.job(job["id"])["status"] == "running"
    # Attempt 3: the run's proposal is already saved, so the model is not called again.
    world.advance(LEASE.total_seconds())
    calls = len(world.model.calls)
    assert world.tick(world.worker(owner="w3")) is True

    done = world.job(job["id"])
    assert done["status"] == "proposed" and done["attempts"] == 3
    assert len(world.model.calls) == calls == 3  # one run
    assert world.count(AgentRun) == 1 and world.count(ProposalRow) == 1


def test_a_job_whose_workers_keep_dying_fails_after_three_attempts(db_url):
    world = World(db_url, [])
    job = world.submit().json()
    for owner in ("a", "b", "c"):
        assert world.jobs.claim(owner, world.now, LEASE, 3) is not None
        world.advance(LEASE.total_seconds())

    assert world.tick() is False

    failed = world.job(job["id"])
    assert failed["status"] == "failed" and failed["error"]["code"] == "worker_lost"
    assert world.model.calls == []


# --- Recovery case 2 ---


def test_recovery_2_a_stale_or_another_users_approval_executes_nothing(db_url):
    world = World(db_url, proposing())
    job = world.submit().json()
    world.tick()
    proposal = world.job(job["id"])["proposal"]
    tracker = world.providers(world.alice_id).tracker
    assert tracker is not None

    stale = world.approve(proposal, proposal_hash="0" * 64)
    bobs = world.approve(proposal, token=world.bob)
    grant = world.approve(proposal, token=world.grant_for(job["id"]))

    assert stale.status_code == 409 and stale.json()["error"]["code"] == "stale_proposal"
    assert bobs.status_code == 404
    assert grant.status_code == 401
    assert world.agent(world.bob).get(f"/v1/jobs/{job['id']}").status_code == 404
    assert tracker.list_issues(20) == []
    assert world.proposals.outcomes(world.alice_id, proposal["id"]) == []
    # The valid control: Alice's own approval of the current hash executes once.
    assert world.approve(proposal).status_code == 200
    assert len(tracker.list_issues(20)) == 1


# --- Recovery case 3 ---


def test_recovery_3_a_lost_tracker_response_then_a_later_failure_ends_with_one_card(db_url):
    tracker, calendar = FakeTaggedTracker(), FakeCalendar()
    owned = build_user_providers({"USER_PROVIDERS": "fake"})("shared")
    connected = UserProviders(
        owned.storage, IssueTrackerAdapter(tracker), EventCalendarAdapter(calendar)
    )
    world = World(db_url, proposing(), connected=connected)
    job = world.submit().json()
    world.tick()
    proposal = world.job(job["id"])["proposal"]
    # The tracker writes the card, then the response is lost.
    tracker.failures.fail_next(
        "create_tagged_issue",
        ServiceError(ErrorCode.PROVIDER_ERROR, "timed out", may_have_applied=True),
        applied=True,
    )
    calendar.failures.fail_next(
        "create", CalendarError(CalendarCode.PROVIDER_UNAVAILABLE, "down", retryable=True)
    )

    lost = world.approve(proposal)  # the card exists, the response is lost
    later = world.approve(proposal)  # the card is found; the calendar fails
    done = world.approve(proposal)

    assert lost.status_code == later.status_code == 502
    assert done.status_code == 200 and done.json()["outcomes"][0]["status"] == "succeeded"
    assert len(tracker.issues) == 1 and len(calendar.events) == 1


# --- Recovery case 4 ---


def test_recovery_4_limits_and_cancellation(db_url):
    world = World(db_url, [])
    jobs = []
    for n in range(3):
        jobs.append(world.submit(f"k{n}").json())
        world.advance(1)  # the worker claims the oldest first
    assert world.submit("k3").status_code == 429  # the open-jobs limit

    # The kill switch pauses claims; nothing starts.
    world.paused = True
    assert world.tick() is False
    world.paused = False
    # A chat run in flight goes first.
    world.service._in_flight["someone"] = 1
    assert world.tick() is False
    del world.service._in_flight["someone"]

    # Cancel a queued job: it never runs.
    world.agent(world.alice).post(f"/v1/jobs/{jobs[0]['id']}/cancel")

    # Cancel a running job: it stops before its next call.
    async def cancel_while_running(_call: ScriptedCall) -> Any:
        world.service.cancel_job(world.alice_id, jobs[1]["id"])
        return call("list_open_issues", "{}", id="call-1")

    world.model.script = [cancel_while_running]
    assert world.tick() is True

    cancelled = world.job(jobs[1]["id"])
    assert world.job(jobs[0]["id"])["status"] == "cancelled"
    assert cancelled["status"] == "cancelled" and cancelled["proposal"] is None
    assert len(world.model.calls) == 1  # the tool call never ran
    assert world.job(jobs[2]["id"])["status"] == "queued"


def test_a_cancelled_job_keeps_a_proposal_it_already_made(db_url):
    world = World(db_url, [])
    job = world.submit().json()

    async def cancel_after_proposing(_call: ScriptedCall) -> Any:
        world.service.cancel_job(world.alice_id, job["id"])
        return answer("Proposed.")

    world.model.script = [
        call("propose_review_meeting", json.dumps(MEETING), id="call-1"),
        cancel_after_proposing,
    ]
    world.tick()

    cancelled = world.job(job["id"])
    assert cancelled["status"] in {"cancelled", "proposed"}
    assert cancelled["proposal"]["status"] == "pending"


def test_the_worker_expires_queued_jobs_before_claiming(db_url):
    world = World(db_url, [])
    job = world.submit().json()
    world.advance(30 * 60)

    assert world.tick() is False

    expired = world.jobs.for_grant(job["id"])
    assert expired is not None and expired.status == "failed"
    assert expired.error_code == "expired"


# --- The job grant ---


def test_a_job_grant_reads_its_users_issues_while_the_job_runs(db_url):
    world = World(db_url, [])
    job = world.submit().json()
    world.jobs.claim("w1", world.now, LEASE, 3)
    alice_tracker = world.providers(world.alice_id).tracker
    bob_tracker = world.providers(world.bob_id).tracker
    assert alice_tracker is not None and bob_tracker is not None
    alice_tracker.create_issue("Alice's card")
    bob_tracker.create_issue("Bob's card")

    issues = world.api(world.grant_for(job["id"])).get("/v1/issues/open")

    assert issues.status_code == 200
    assert [issue["title"] for issue in issues.json()["issues"]] == ["Alice's card"]


def test_a_job_grant_cannot_approve_execute_or_act_as_a_session(db_url):
    world = World(db_url, proposing())
    job = world.submit().json()
    world.jobs.claim("w1", world.now, LEASE, 3)
    grant = world.grant_for(job["id"])
    conversation = world.proposals.create_conversation(world.alice_id, "UTC", world.now)
    from meeting_prep.agent.proposals import REVIEW_MEETING, Action

    proposal = world.proposals.create_proposal(
        world.alice_id, conversation.id, None, [Action(REVIEW_MEETING, MEETING)], world.now
    )
    approval = world.proposals.approve(world.alice_id, proposal, world.now)
    api = world.api(grant)

    execute = api.post(
        f"/v1/proposals/{proposal.id}/execute",
        json={"approval_id": approval.id, "proposal_hash": proposal.hash},
    )
    approve = world.agent(grant).post(
        f"/v1/proposals/{proposal.id}/approve", json={"proposal_hash": proposal.hash}
    )

    assert execute.status_code == 401 and approve.status_code == 401
    assert api.get("/v1/auth/session").status_code == 401
    assert api.get("/v1/connections").status_code in {401, 404}
    assert world.agent(grant).get(f"/v1/jobs/{job['id']}").status_code == 401
    assert world.proposals.outcomes(world.alice_id, proposal.id) == []


def test_a_job_grant_cannot_read_another_users_data(db_url):
    world = World(db_url, [])
    alices = world.submit().json()
    bobs = world.submit(token=world.bob).json()
    world.jobs.claim("w1", world.now, LEASE, 3)
    world.jobs.claim("w1", world.now, LEASE, 3)
    alice_grant = world.grant_for(alices["id"])
    tampered = alice_grant[:-1] + ("1" if alice_grant.endswith("0") else "0")
    # Bob's job ID with an HMAC computed for Alice.
    forged = job_grant_token(KEY, bobs["id"], world.alice_id, 1)
    wrong_key = job_grant_token(b"x" * 32, alices["id"], world.alice_id, 1)

    for token in (forged, wrong_key, tampered, "job_" + "a" * 32 + "_" + "b" * 64):
        assert world.api(token).get("/v1/issues/open").status_code == 401, token
    assert world.api(alice_grant).get("/v1/issues/open").status_code == 200


def test_a_job_grant_stops_working_when_the_job_ends(db_url):
    world = World(db_url, proposing())
    job = world.submit().json()
    world.jobs.claim("w1", world.now, LEASE, 3)
    grant = world.grant_for(job["id"])
    assert world.api(grant).get("/v1/issues/open").status_code == 200

    world.advance(LEASE.total_seconds())  # the lease ran out
    assert world.api(grant).get("/v1/issues/open").status_code == 401

    world.tick()  # reclaimed: attempt 2 runs and finishes the job
    assert world.job(job["id"])["status"] == "proposed"
    assert world.api(grant).get("/v1/issues/open").status_code == 401
    assert world.api(world.grant_for(job["id"])).get("/v1/issues/open").status_code == 401


def test_without_job_grant_key_the_worker_does_not_start_and_says_why(db_url, caplog):
    world = World(db_url, [])
    caplog.set_level(logging.WARNING)

    assert build_worker(world.service, {}) is None
    assert build_worker(world.service, {"JOB_GRANT_KEY": "short"}) is None
    assert "JOB_GRANT_KEY" in caplog.text
    assert isinstance(build_worker(world.service, {"JOB_GRANT_KEY": "k" * 32}), JobWorker)


def test_the_user_api_refuses_grants_without_a_key(db_url):
    world = World(db_url, [])
    job = world.submit().json()
    world.jobs.claim("w1", world.now, LEASE, 3)
    app = build_user_app(world.auth, FakeIdentity(), world.proposals, world.providers)

    response = TestClient(app, base_url=ORIGIN).get(
        "/v1/issues/open", headers=bearer(world.grant_for(job["id"]))
    )

    assert response.status_code == 401


def test_grant_tokens_never_look_like_sessions():
    token = job_grant_token(KEY, "a" * 32, "user", 1)
    assert token.startswith("job_") and len(token) != 43  # a session token is 43
