"""Background agent jobs, part 1: the table, the store and the routes (DESIGN.md section 12).

There is no worker yet, so a job stays queued until it is cancelled or expires. Like
the other agent tests, these run the real service and app on SQLite with the scripted
model and the fake API: no network, no live model.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, update

from meeting_prep.agent.app import create_app, current_user
from meeting_prep.agent.budget import MessageLimits
from meeting_prep.agent.model import ScriptedModel
from meeting_prep.agent.service import AgentService
from meeting_prep.db import create_engine_for, head_revisions, upgrade
from meeting_prep.db.agent_store import AgentStore
from meeting_prep.db.tables.agent import AgentJobRow
from tests.fake_api import FakeApi

START = datetime(2026, 12, 5, 21, 0, tzinfo=UTC)
REQUEST = {"text": "Prepare my next sprint review.", "time_zone": "America/New_York"}


@pytest.fixture
def db_url(tmp_path) -> str:
    url = f"sqlite:///{tmp_path / 'agent.sqlite3'}"
    upgrade(url)
    return url


class Jobs:
    """The agent service with a clock the test moves and a kill switch it flips."""

    def __init__(self, url: str, message_limits: MessageLimits | None = None) -> None:
        self.engine = create_engine_for(url)
        self.now = START
        self.paused = False
        self.service = AgentService(
            AgentStore(self.engine),
            ScriptedModel([]),  # a job never calls the model in part 1
            FakeApi(),
            now=lambda: self.now,
            message_limits=message_limits,
            writes_paused=lambda: self.paused,
        )
        self.app = create_app(self.service)

    def client(self, user: str = "user-a") -> TestClient:
        self.app.dependency_overrides[current_user] = lambda: user
        return TestClient(self.app)

    def submit(self, key: str, body: dict[str, Any] = REQUEST, user: str = "user-a") -> Any:
        return self.client(user).post("/v1/jobs", json=body, headers={"Idempotency-Key": key})

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)

    def cancel(self, job_id: str, user: str = "user-a") -> Any:
        return self.client(user).post(f"/v1/jobs/{job_id}/cancel")

    def get(self, job_id: str, user: str = "user-a") -> Any:
        return self.client(user).get(f"/v1/jobs/{job_id}")

    def set_status(self, job_id: str, status: str) -> None:
        """What the worker will do in part 2."""
        with self.engine.begin() as connection:
            connection.execute(
                update(AgentJobRow).where(AgentJobRow.id == job_id).values(status=status)
            )

    def count(self) -> int:
        with self.engine.connect() as connection:
            return len(connection.execute(AgentJobRow.__table__.select()).all())


@pytest.fixture
def jobs(db_url) -> Jobs:
    return Jobs(db_url)


def error(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


# --- Submit and the job's shape ---


def test_a_submit_is_202_with_a_queued_job(jobs):
    response = jobs.submit("key-1")

    assert response.status_code == 202
    job = response.json()
    assert set(job) == {
        "id",
        "status",
        "text",
        "time_zone",
        "conversation_id",
        "proposal",
        "reply",
        "error",
        "attempts",
        "created_at",
        "started_at",
        "finished_at",
    }
    assert len(job["id"]) == 32 and job["status"] == "queued"
    assert (job["text"], job["time_zone"]) == (REQUEST["text"], REQUEST["time_zone"])
    assert job["attempts"] == 0 and job["created_at"] == START.isoformat()
    for empty in ("conversation_id", "proposal", "reply", "error", "started_at", "finished_at"):
        assert job[empty] is None
    assert jobs.get(job["id"]).json() == job


def test_a_repeated_submit_returns_the_same_job(jobs):
    first = jobs.submit("key-1")
    again = jobs.submit("key-1")

    assert (first.status_code, again.status_code) == (202, 200)
    assert again.json() == first.json()
    assert jobs.count() == 1


def test_the_same_key_with_another_request_is_409(jobs):
    jobs.submit("key-1")

    response = jobs.submit("key-1", {**REQUEST, "text": "Something else."})

    assert response.status_code == 409 and error(response) == "idempotency_conflict"
    assert jobs.count() == 1


@pytest.mark.parametrize(
    ("headers", "body"),
    [
        ({}, REQUEST),
        ({"Idempotency-Key": ""}, REQUEST),
        ({"Idempotency-Key": "k" * 65}, REQUEST),
        ({"Idempotency-Key": "key-1"}, {**REQUEST, "text": ""}),
        ({"Idempotency-Key": "key-1"}, {**REQUEST, "text": "x" * 4001}),
        ({"Idempotency-Key": "key-1"}, {**REQUEST, "time_zone": "Mars/Base"}),
        ({"Idempotency-Key": "key-1"}, {"text": "Prepare it."}),
    ],
    ids=["no key", "empty key", "long key", "empty text", "long text", "bad zone", "no zone"],
)
def test_an_invalid_submit_is_400_and_stores_nothing(jobs, headers, body):
    response = jobs.client().post("/v1/jobs", json=body, headers=headers)

    assert response.status_code == 400 and error(response) == "invalid_request"
    assert jobs.count() == 0


# --- Limits ---


def test_a_fourth_open_job_is_429(jobs):
    for key in ("k1", "k2", "k3"):
        assert jobs.submit(key).status_code == 202

    refused = jobs.submit("k4")

    assert refused.status_code == 429 and error(refused) == "job_limit"
    assert int(refused.headers["Retry-After"]) > 0
    assert jobs.count() == 3
    jobs.cancel(jobs.client().get("/v1/jobs").json()["jobs"][0]["id"])
    assert jobs.submit("k4").status_code == 202  # a cancelled job is no longer open


def test_the_daily_job_limit(jobs):
    for number in range(20):
        submitted = jobs.submit(f"k{number}")
        assert submitted.status_code == 202, submitted.text
        jobs.cancel(submitted.json()["id"])
        jobs.advance(61)  # stay under the 5 messages a minute

    refused = jobs.submit("k20")

    assert refused.status_code == 429 and error(refused) == "job_limit"
    # The first job leaves the 24-hour window first.
    assert int(refused.headers["Retry-After"]) == 24 * 3600 - 20 * 61
    jobs.advance(int(refused.headers["Retry-After"]))
    assert jobs.submit("k20").status_code == 202


def test_a_job_counts_as_a_message(db_url):
    jobs = Jobs(db_url, MessageLimits(per_minute=2, per_day=50))
    conversation = jobs.client().post("/v1/conversations", json={"time_zone": "UTC"}).json()
    assert jobs.submit("k1").status_code == 202
    assert jobs.submit("k2").status_code == 202

    refused = jobs.submit("k3")
    chat = jobs.client().post(
        f"/v1/conversations/{conversation['id']}/messages", json={"text": "Hello"}
    )

    assert refused.status_code == 429 and error(refused) == "job_limit"
    assert chat.status_code == 429 and error(chat) == "rate_limited"
    assert jobs.service.model.calls == []  # type: ignore[attr-defined]


def test_a_job_queued_for_30_minutes_expires(jobs):
    job = jobs.submit("k1").json()
    jobs.advance(30 * 60 - 1)
    assert jobs.get(job["id"]).json()["status"] == "queued"

    jobs.advance(1)
    expired = jobs.get(job["id"]).json()

    assert expired["status"] == "failed"
    assert expired["error"]["code"] == "expired"
    assert expired["finished_at"] == jobs.now.isoformat()
    assert jobs.cancel(job["id"]).json() == expired  # a finished job is unchanged


def test_an_expired_job_is_no_longer_open(jobs):
    for key in ("k1", "k2", "k3"):
        jobs.submit(key)
        jobs.advance(61)
    jobs.advance(30 * 60)

    assert jobs.submit("k4").status_code == 202


# --- Cancel ---


def test_cancel_a_queued_job(jobs):
    job = jobs.submit("k1").json()
    jobs.advance(5)

    cancelled = jobs.cancel(job["id"])

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["finished_at"] == jobs.now.isoformat()
    assert jobs.cancel(job["id"]).json() == cancelled.json()


def test_cancel_a_running_job_asks_the_worker_to_stop(jobs):
    job = jobs.submit("k1").json()
    jobs.set_status(job["id"], "running")

    cancelled = jobs.cancel(job["id"])

    assert cancelled.status_code == 200 and cancelled.json()["status"] == "running"
    with jobs.engine.connect() as connection:
        row = connection.execute(
            AgentJobRow.__table__.select().where(AgentJobRow.id == job["id"])
        ).one()
    assert row.cancel_requested is True


# --- The kill switch ---


def test_with_the_switch_on_submit_is_503_and_reads_and_cancel_still_work(jobs):
    job = jobs.submit("k1").json()
    jobs.paused = True

    refused = jobs.submit("k2")

    assert refused.status_code == 503 and error(refused) == "writes_paused"
    assert jobs.count() == 1
    assert jobs.get(job["id"]).status_code == 200
    assert jobs.client().get("/v1/jobs").status_code == 200
    assert jobs.cancel(job["id"]).json()["status"] == "cancelled"


# --- Another user's IDs and the list ---


def test_another_users_job_is_404_and_not_listed(jobs):
    job = jobs.submit("k1").json()

    assert jobs.get(job["id"], user="user-b").status_code == 404
    assert error(jobs.get(job["id"], user="user-b")) == "not_found"
    assert jobs.cancel(job["id"], user="user-b").status_code == 404
    assert jobs.client("user-b").get("/v1/jobs").json() == {"jobs": [], "next_cursor": None}
    assert jobs.get(job["id"]).json()["status"] == "queued"  # user B changed nothing
    # The same key from another user is that user's own job.
    theirs = jobs.submit("k1", user="user-b")
    assert theirs.status_code == 202 and theirs.json()["id"] != job["id"]


def test_the_list_is_newest_first_filters_by_status_and_pages(jobs):
    ids = []
    for key in ("k1", "k2", "k3"):
        ids.append(jobs.submit(key).json()["id"])
        jobs.advance(61)
    jobs.cancel(ids[0])
    client = jobs.client()

    everything = client.get("/v1/jobs").json()
    first = client.get("/v1/jobs", params={"limit": 2}).json()
    second = client.get("/v1/jobs", params={"limit": 2, "cursor": first["next_cursor"]}).json()
    queued = client.get("/v1/jobs", params={"status": "queued"}).json()

    assert [job["id"] for job in everything["jobs"]] == ids[::-1]
    assert everything["next_cursor"] is None
    assert [job["id"] for job in first["jobs"]] == [ids[2], ids[1]]
    assert [job["id"] for job in second["jobs"]] == [ids[0]] and second["next_cursor"] is None
    assert [job["id"] for job in queued["jobs"]] == [ids[2], ids[1]]


@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 51}, {"status": "done"}, {"cursor": "f" * 32}]
)
def test_an_invalid_list_query_is_400(jobs, params):
    response = jobs.client().get("/v1/jobs", params=params)

    assert response.status_code == 400 and error(response) == "invalid_request"


def test_every_job_route_is_401_without_a_signed_in_user(jobs):
    jobs.app.dependency_overrides.clear()
    client = TestClient(jobs.app)
    for method, path in [
        ("post", "/v1/jobs"),
        ("get", "/v1/jobs"),
        ("get", f"/v1/jobs/{'a' * 32}"),
        ("post", f"/v1/jobs/{'a' * 32}/cancel"),
    ]:
        response = getattr(client, method)(path, headers={"Idempotency-Key": "k"})
        assert response.status_code == 401, path


# --- The migration ---


def test_migration_0007_is_the_single_head_and_creates_agent_jobs(db_url):
    assert tuple(head_revisions()) == ("0007",)
    engine = create_engine_for(db_url)
    try:
        inspector = inspect(engine)
        unique = [set(c["column_names"]) for c in inspector.get_unique_constraints("agent_jobs")]
    finally:
        engine.dispose()
    assert {"user_id", "idempotency_key"} in unique
