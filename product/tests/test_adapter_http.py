"""Exercise the fixed workflow through HTTP, using the configured adapter boundary."""

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from calendar_contract import CalendarError
from calendar_contract import ErrorCode as CalendarCode
from cloud_storage_api import FileInfo, ProviderUnavailableError
from fastapi.testclient import TestClient
from issue_tracker_contract import ErrorCode, Issue, ServiceError

from meeting_prep.adapters.calendar import EventCalendarAdapter
from meeting_prep.adapters.storage import DocumentStorageAdapter
from meeting_prep.adapters.tracker import IssueTrackerAdapter
from meeting_prep.api.main import MAX_REQUEST_BYTES, build_app
from meeting_prep.fakes import FakeCalendar, FakeStorage, FakeTracker
from meeting_prep.orchestrator import Orchestrator

_HEADERS = {"Authorization": "Bearer test-key"}
_REQUEST = {
    "title": "private meeting title",
    "start": "2026-11-25T18:00:00Z",
    "end": "2026-11-25T19:00:00Z",
    "agenda": ["private agenda item"],
}


class TaggedTracker(FakeTracker):
    """Model token lookup independently of titles and the list of open issues."""

    def __init__(self) -> None:
        super().__init__()
        self.tokens: dict[str, Issue] = {}
        self.queries: list[str] = []
        self.attempts = 0
        self.lose_response = False
        self.lose_lookup = False

    def create_tagged_issue(self, title: str, creation_token: str) -> Issue:
        self.attempts += 1
        issue = super().create_issue(title)
        self.tokens[creation_token] = issue
        if self.lose_response:
            raise ServiceError(
                ErrorCode.PROVIDER_ERROR, "private provider response", may_have_applied=True
            )
        return issue

    def find_tagged_issue(self, creation_token: str) -> Issue | None:
        self.queries.append(creation_token)
        if self.lose_lookup:
            raise ServiceError(ErrorCode.PROVIDER_ERROR, "private provider response")
        return self.tokens.get(creation_token)


def _app(
    tracker: FakeTracker | None = None,
    calendar: FakeCalendar | None = None,
    storage: FakeStorage | None = None,
    clock: Callable[[], datetime] = lambda: datetime(2026, 11, 24, tzinfo=UTC),
):
    tracker = tracker if tracker is not None else FakeTracker()
    calendar = calendar if calendar is not None else FakeCalendar()
    storage = storage if storage is not None else FakeStorage()
    workflow = Orchestrator(
        DocumentStorageAdapter(storage),
        IssueTrackerAdapter(tracker),
        EventCalendarAdapter(calendar),
        clock=clock,
    )
    app = build_app(
        workflow,
        api_key="test-key",
        commit="test-commit",
        storage_health=storage.check_health,
        tracker_health=lambda: tracker.list_issues(limit=1),
    )
    return TestClient(app), storage, tracker, calendar


def test_authentication_and_body_limits_precede_provider_calls():
    client, storage, tracker, calendar = _app()
    for headers, content, status in [
        ({}, b"{", 401),
        ({"Authorization": "Bearer wrong"}, b"{", 401),
        (_HEADERS, b"{", 400),
        (_HEADERS, b" " * (MAX_REQUEST_BYTES + 1), 400),
        (_HEADERS, b"[]", 400),
    ]:
        assert (
            client.post("/v1/review-meetings", headers=headers, content=content).status_code
            == status
        )
    assert not any(provider.calls for provider in (storage, tracker, calendar))


def test_health_and_replay():
    client, storage, tracker, calendar = _app()
    assert client.get("/health").json() == {"status": "ok", "commit": "test-commit"}
    assert not storage.calls and not tracker.calls and not calendar.calls
    assert client.get("/health/providers").status_code == 401
    health = client.get("/health/providers", headers=_HEADERS)
    assert health.status_code == 200
    assert health.json()["providers"] == {"storage": "ok", "tracker": "ok", "calendar": "unchecked"}
    first = client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
    assert first.status_code == 201
    calls = [len(provider.calls) for provider in (tracker, calendar)]
    replay = client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
    assert replay.status_code == 200 and replay.json()["replayed"]
    assert replay.json()["run_id"] == first.json()["run_id"]
    assert [len(provider.calls) for provider in (tracker, calendar)] == calls


def test_openapi_describes_the_authenticated_workflow():
    client, *_ = _app()
    schema = client.get("/openapi.json").json()
    post = schema["paths"]["/v1/review-meetings"]["post"]
    assert post["security"] == [{"ProductBearer": []}]
    request_schema = post["requestBody"]["content"]["application/json"]["schema"]
    assert set(request_schema["required"]) == set(_REQUEST)


@pytest.mark.parametrize("cause", ["provider_status=429", "provider_status=404", "secret-value"])
def test_refused_tracker_write_needs_operator_action_and_logs_only_safe_cause(cause, caplog):
    client, _, tracker, calendar = _app()
    tracker.failures.fail_next(
        "create_issue",
        ServiceError(
            ErrorCode.PROVIDER_ERROR,
            "private provider response",
            cause=cause,
            may_have_applied=False,
        ),
    )
    response = client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
    error = response.json()["error"]
    assert response.status_code == 502
    assert error["code"] == "provider_error"
    assert error["retryable"] is False and error["may_have_applied"] is False
    assert not tracker.issues and not calendar.calls
    failure = json.loads(caplog.records[-1].getMessage())
    assert failure["provider_code"] == "PROVIDER_ERROR"
    assert failure["provider_cause"] == (cause if cause != "secret-value" else None)
    for secret in (
        "private provider response",
        "private meeting title",
        "private agenda item",
        "test-key",
        "secret-value",
    ):
        assert secret not in response.text
        assert secret not in caplog.text


def test_lost_tracker_response_adopts_card_even_if_absent_from_open_list():
    tracker = TaggedTracker()
    tracker.lose_response = True
    client, _, _, calendar = _app(tracker)
    lost = client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
    assert lost.status_code == 502
    error = lost.json()["error"]
    assert error["retryable"] is True and error["may_have_applied"] is True
    assert not calendar.calls
    (token,) = tracker.tokens
    card = tracker.tokens[token]
    assert len(token) == 64 and token.startswith(lost.json()["run"]["run_id"])
    tracker.issues.clear()  # Simulate the card no longer being visible in list_issues.
    tracker.lose_lookup = True
    failed_lookup = client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
    assert failed_lookup.status_code == 502
    assert failed_lookup.json()["error"]["may_have_applied"] is True
    assert failed_lookup.json()["error"]["retryable"] is True
    assert tracker.attempts == 1
    assert not calendar.calls
    tracker.lose_lookup = False
    resumed = client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
    assert resumed.status_code == 201
    assert resumed.json()["issue"]["id"] == card.id
    assert tracker.queries == [token, token]
    assert tracker.attempts == 1


class _SlowStorage(FakeStorage):
    """The next record replace succeeds but moves the clock forward (#148)."""

    def __init__(self, advance: Callable[[int], None]) -> None:
        super().__init__()
        self.advance = advance
        self.delay = 0

    def replace(self, path: str, content: bytes) -> FileInfo:
        result = super().replace(path, content)
        if self.delay:
            self.advance(self.delay)
            self.delay = 0
        return result


@pytest.mark.parametrize("delay", [0, 25], ids=["control", "slow_recovery_lease"])
def test_slow_recovery_lease_keeps_an_unknown_card_unknown(delay):
    """#148: a slow lease write after a lost tracker response must not lead to a second card."""
    now = [datetime(2026, 11, 24, tzinfo=UTC)]

    def advance(seconds: int) -> None:
        now[0] += timedelta(seconds=seconds)

    storage, tracker = _SlowStorage(advance), TaggedTracker()
    client, _, _, calendar = _app(tracker, storage=storage, clock=lambda: now[0])

    def post() -> tuple[int, dict[str, object], str]:
        response = client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
        data = response.json()
        run = data.get("run", data)
        record = json.loads(storage.files[run["record"]["path"]].content)
        return response.status_code, run, record["steps"]["create_issue"]["state"]

    tracker.lose_response = True
    status, first, state = post()
    assert (status, state, len(tracker.issues)) == (502, "unknown", 1)
    tracker.lose_response = False
    storage.delay = delay
    if delay:
        status, retry, state = post()
        assert (status, retry["run_id"]) == (503, first["run_id"])
        assert state == "unknown"  # the earlier create may have landed
        assert tracker.attempts == 1
    status, final, state = post()
    assert (status, final["run_id"], state) == (201, first["run_id"], "done")
    assert final["status"] == "completed" and len(calendar.events) == 1
    assert sum(path.startswith("/reviews/") for path in storage.files) == 1
    assert len(tracker.issues) == 1, "one meeting should create only one card"
    assert tracker.attempts == 1 and len(tracker.queries) == 1


def test_lost_calendar_response_is_never_replayed():
    calendar = FakeCalendar()
    calendar.failures.fail_next(
        "create",
        CalendarError(CalendarCode.PROVIDER_ERROR, "private provider response", retryable=False),
        applied=True,
    )
    client, _, _, _ = _app(calendar=calendar)
    first = client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
    assert first.status_code == 502
    assert first.json()["error"]["may_have_applied"] is True
    assert first.json()["error"]["retryable"] is False
    retry = client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
    assert retry.status_code == 409
    assert retry.json()["error"]["code"] == "outcome_unknown"
    assert calendar.operations_called() == ["create"]


class AgendaFailsOnce(FakeStorage):
    """The first agenda write fails as if storage were unreachable; the record writes work."""

    def __init__(self) -> None:
        super().__init__()
        self.fail_agenda = True

    def create(self, path: str, content: bytes) -> FileInfo:
        if path.startswith("/reviews/") and self.fail_agenda:
            self.fail_agenda = False
            raise ProviderUnavailableError("controlled agenda failure")
        return super().create(path, content)


@pytest.mark.parametrize("partial", [False, True], ids=["completed", "agenda failed"])
def test_a_saved_run_replays_or_finishes_after_the_start_time(partial):
    """#138, as Team 2 reproduced it: 10 s before the start, then 1 s after it."""
    now = [datetime(2026, 11, 25, 17, 59, 50, tzinfo=UTC)]  # _REQUEST starts at 18:00:00Z
    storage = AgendaFailsOnce() if partial else FakeStorage()
    client, storage, tracker, calendar = _app(storage=storage, clock=lambda: now[0])
    first = _post(client)
    assert first.status_code == (503 if partial else 201)
    now[0] += timedelta(seconds=11)

    retry = _post(client)

    assert retry.status_code == (201 if partial else 200), retry.text
    assert retry.json()["status"] == "completed"
    assert retry.json()["replayed"] is (not partial)
    assert len(tracker.issues) == len(calendar.events) == 1
    assert sum(path.startswith("/reviews/") for path in storage.files) == 1


def test_a_new_meeting_after_its_start_is_still_refused():
    later = datetime(2026, 11, 25, 18, 0, 1, tzinfo=UTC)
    client, storage, tracker, calendar = _app(clock=lambda: later)

    response = _post(client)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"
    assert response.json()["run"] is None
    assert not storage.files and not tracker.calls and not calendar.calls


def _post(client: TestClient):
    return client.post("/v1/review-meetings", headers=_HEADERS, json=_REQUEST)
