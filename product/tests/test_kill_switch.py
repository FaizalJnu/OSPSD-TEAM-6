"""The kill switch: one row in the shared database stops new agent runs and every
provider write, while reads, run status, rejecting and sign-in keep working.

Every test flips the switch with the real CLI on a migrated SQLite database, between
requests to an app that is already running, so no restart is involved.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from meeting_prep.adapters.calendar import EventCalendarAdapter
from meeting_prep.adapters.storage import DocumentStorageAdapter
from meeting_prep.adapters.tracker import IssueTrackerAdapter
from meeting_prep.agent.proposals import REVIEW_MEETING, Action
from meeting_prep.api.main import build_app
from meeting_prep.api.providers import build_user_providers
from meeting_prep.api.sign_in import SessionAuth
from meeting_prep.api.user_api import build_user_app
from meeting_prep.db import create_engine_for, upgrade
from meeting_prep.db.agent_store import AgentStore
from meeting_prep.db.control_store import ControlStore
from meeting_prep.db.identity_store import IdentityStore
from meeting_prep.fakes import FakeCalendar, FakeStorage, FakeTracker
from meeting_prep.kill_switch import main
from meeting_prep.orchestrator import Orchestrator
from tests.fake_api import FakeApi
from tests.test_agent_app import Agent, propose, proposed
from tests.test_user_api import MEETING, NOW, ORIGIN, FakeIdentity, bearer, signed_in_token

CHANGED = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)


@pytest.fixture
def db_url(tmp_path) -> str:
    url = f"sqlite:///{tmp_path / 'controls.sqlite3'}"
    upgrade(url)
    return url


def switch(url: str, *args: str) -> int:
    return main(list(args), env={"DATABASE_URL": url}, now=lambda: CHANGED)


def turn_on(url: str) -> None:
    assert switch(url, "on", "--reason", "game day", "--by", "debasmith") == 0


def turn_off(url: str) -> None:
    assert switch(url, "off", "--reason", "recovered", "--by", "debasmith") == 0


def code(response: Any) -> str:
    value: str = response.json()["error"]["code"]
    return value


# --- The setting and its CLI ---


def test_writes_are_allowed_until_the_switch_is_turned_on(db_url, capsys):
    assert ControlStore(create_engine_for(db_url)).writes_paused() is False
    assert switch(db_url, "status") == 0
    assert "writes: allowed (the kill switch has never been turned on)" in capsys.readouterr().out


def test_the_cli_turns_it_on_and_off_and_shows_who_and_why(db_url, capsys):
    turn_on(db_url)
    assert switch(db_url, "status") == 0
    out = capsys.readouterr().out
    assert "writes: PAUSED since 2026-12-01T15:00:00+00:00 by debasmith: game day" in out

    turn_off(db_url)
    assert switch(db_url, "status") == 0
    assert "writes: allowed since 2026-12-01T15:00:00+00:00 by debasmith: recovered" in (
        capsys.readouterr().out
    )
    assert ControlStore(create_engine_for(db_url)).writes_paused() is False


def test_the_state_survives_a_restart(db_url):
    turn_on(db_url)

    # A new process: a new engine on the same database.
    restarted = ControlStore(create_engine_for(db_url))

    state = restarted.writes()
    assert state.paused is True
    assert (state.reason, state.changed_by) == ("game day", "debasmith")


def test_the_cli_needs_a_reason_and_a_database_and_never_prints_the_url(tmp_path, capsys):
    with pytest.raises(SystemExit) as usage:
        main(["on"], env={"DATABASE_URL": "sqlite://"})
    assert usage.value.code == 2
    assert main(["status"], env={}) == 2
    assert "DATABASE_URL is not set" in capsys.readouterr().err

    # A database that was never migrated has no service_controls table.
    url = f"sqlite:///{tmp_path / 'secret-name.sqlite3'}"
    assert main(["status"], env={"DATABASE_URL": url}) == 2
    err = capsys.readouterr().err
    assert "python -m meeting_prep.db upgrade" in err and "secret-name" not in err
    assert main(["on", "--reason", " "], env={"DATABASE_URL": url}) == 2


# --- The agent service ---


def test_with_the_switch_on_the_agent_starts_no_run_and_approves_nothing(db_url):
    api = FakeApi()
    agent = Agent(db_url, propose(), api)
    agent.service.writes_paused = ControlStore(create_engine_for(db_url)).writes_paused
    conversation, proposal = proposed(agent)
    calls_before = len(agent.model.calls)
    client = agent.client()
    approve = f"/v1/proposals/{proposal['id']}/approve"
    exact = {"proposal_hash": proposal["proposal_hash"]}

    turn_on(db_url)

    message = client.post(f"/v1/conversations/{conversation}/messages", json={"text": "Again"})
    assert message.status_code == 503 and code(message) == "writes_paused"
    approved = client.post(approve, json=exact)
    assert approved.status_code == 503 and code(approved) == "writes_paused"
    assert len(agent.model.calls) == calls_before  # the model was not called
    assert api.executed() == []
    # Reads and status still work, and nothing changed.
    assert client.get(f"/v1/conversations/{conversation}").status_code == 200
    assert client.get(f"/v1/proposals/{proposal['id']}").json()["status"] == "pending"
    assert client.post("/v1/conversations", json={"time_zone": "UTC"}).status_code == 201

    turn_off(db_url)

    executed = client.post(approve, json=exact)
    assert executed.status_code == 200 and executed.json()["status"] == "executed"
    assert len(api.executed()) == 1


def test_with_the_switch_on_a_proposal_can_be_rejected_and_finished_results_stay_readable(
    db_url,
):
    api = FakeApi()
    # A different meeting: repeating an executed one makes no new proposal (#199).
    second = {**MEETING, "agenda": ["Open bugs", "Release"]}
    agent = Agent(db_url, [*propose(), *propose(second, id="call-2")], api)
    agent.service.writes_paused = ControlStore(create_engine_for(db_url)).writes_paused
    _, done = proposed(agent)
    client = agent.client()
    exact = {"proposal_hash": done["proposal_hash"]}
    first = client.post(f"/v1/proposals/{done['id']}/approve", json=exact)
    assert first.status_code == 200
    _, pending = proposed(agent)

    turn_on(db_url)

    again = client.post(f"/v1/proposals/{done['id']}/approve", json=exact)
    assert again.status_code == 200 and again.json()["outcomes"] == first.json()["outcomes"]
    rejected = client.post(f"/v1/proposals/{pending['id']}/reject")
    assert rejected.status_code == 200 and rejected.json()["status"] == "rejected"
    assert len(api.executed()) == 1


# --- The user API ---


@pytest.fixture
def user_api(db_url):
    engine = create_engine_for(db_url)
    store = IdentityStore(engine)
    auth = SessionAuth(store, ORIGIN, clock=lambda: NOW)
    proposals = AgentStore(engine)
    providers = build_user_providers({"USER_PROVIDERS": "fake"})
    app = build_user_app(
        auth,
        FakeIdentity(),
        proposals,
        providers,
        writes_paused=ControlStore(engine).writes_paused,
    )
    return store, proposals, providers, TestClient(app, base_url=ORIGIN)


def test_with_the_switch_on_the_user_api_executes_nothing_and_serves_reads(db_url, user_api):
    store, proposals, providers, client = user_api
    token, user = signed_in_token(store, "alice")
    conversation = proposals.create_conversation(user, "UTC", NOW)
    proposal = proposals.create_proposal(
        user, conversation.id, None, [Action(REVIEW_MEETING, MEETING)], NOW
    )
    approval = proposals.approve(user, proposal, NOW)
    route = f"/v1/proposals/{proposal.id}/execute"
    exact = {"proposal_hash": proposal.hash, "approval_id": approval.id}
    tracker = providers(user).tracker
    assert tracker is not None

    turn_on(db_url)

    refused = client.post(route, headers=bearer(token), json=exact)
    assert refused.status_code == 503 and code(refused) == "writes_paused"
    assert tracker.list_issues(10) == []  # no provider write
    assert client.get("/v1/issues/open", headers=bearer(token)).status_code == 200
    assert client.get("/v1/calendar/upcoming", headers=bearer(token)).status_code == 200
    assert client.get("/v1/auth/session", headers=bearer(token)).status_code == 200
    assert client.get("/health").status_code == 200

    turn_off(db_url)

    done = client.post(route, headers=bearer(token), json=exact)
    assert done.status_code == 200 and done.json()["outcomes"][0]["status"] == "succeeded"
    assert len(tracker.list_issues(10)) == 1

    # A finished execution is a stored result: it stays readable with the switch on.
    turn_on(db_url)
    assert client.post(route, headers=bearer(token), json=exact).json() == done.json()
    assert (
        client.post("/v1/auth/sign-out", headers={"Origin": ORIGIN, **bearer(token)}).status_code
        == 204
    )


# --- POST /v1/review-meetings ---


def test_with_the_switch_on_review_meetings_are_refused_before_any_provider_call(db_url):
    storage, tracker, calendar = FakeStorage(), FakeTracker(), FakeCalendar()
    workflow = Orchestrator(
        DocumentStorageAdapter(storage),
        IssueTrackerAdapter(tracker),
        EventCalendarAdapter(calendar),
        clock=lambda: NOW,
    )
    app = build_app(
        workflow,
        api_key="test-key",
        commit="test-commit",
        storage_health=storage.check_health,
        tracker_health=lambda: tracker.list_issues(limit=1),
        writes_paused=ControlStore(create_engine_for(db_url)).writes_paused,
    )
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-key"}

    turn_on(db_url)

    refused = client.post("/v1/review-meetings", headers=headers, json=MEETING)
    assert refused.status_code == 503
    assert refused.json()["error"]["code"] == "writes_paused"
    assert refused.json()["error"]["retryable"] is True
    assert not storage.calls and not tracker.calls and not calendar.calls
    assert client.get("/health").status_code == 200
    # The key check still comes first.
    assert client.post("/v1/review-meetings", json=MEETING).status_code == 401

    turn_off(db_url)

    assert client.post("/v1/review-meetings", headers=headers, json=MEETING).status_code == 201
