"""The agent service over HTTP: conversations, proposals, approvals, restarts, records, isolation.

Each test runs the real app on a SQLite database built by the migrations, with the
scripted model and the fake API client. No network.
"""

import asyncio
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from meeting_prep.agent.api_client import ApiError
from meeting_prep.agent.app import create_app, current_user
from meeting_prep.agent.budget import BudgetLimits, TokenBudget
from meeting_prep.agent.loop import Limits, prompt_estimate
from meeting_prep.agent.model import Message, ModelError, ScriptedModel, ScriptStep
from meeting_prep.agent.proposals import (
    REVIEW_MEETING,
    Action,
    Approval,
    approval_matches,
    canonical_json,
    proposal_hash,
)
from meeting_prep.agent.service import (
    DEFAULT_LIMITS,
    PROMPT_VERSION,
    AgentError,
    AgentService,
    current_date_line,
    system_prompt,
)
from meeting_prep.db import create_engine_for, upgrade
from meeting_prep.db.agent_store import AgentStore
from tests.fake_api import FakeApi

NOW = datetime(2026, 11, 18, 21, 0, tzinfo=UTC)
MEETING = {
    "title": "Sprint 12 review",
    "start": "2026-11-20T15:00:00-05:00",
    "end": "2026-11-20T15:30:00-05:00",
    "agenda": ["Open bugs"],
}
answer, call = ScriptedModel.answer, ScriptedModel.call
NEW_YORK = {"time_zone": "America/New_York"}


def propose(meeting: dict[str, Any] = MEETING, id: str = "call-1") -> list[ScriptStep]:
    return [call("propose_review_meeting", json.dumps(meeting), id=id), answer("Proposed.")]


@pytest.fixture
def db_url(tmp_path) -> str:
    url = f"sqlite:///{tmp_path / 'agent.sqlite3'}"
    upgrade(url)
    return url


class Agent:
    """One instance of the agent service: its own engine, model and app."""

    def __init__(
        self,
        url: str,
        script: Sequence[ScriptStep],
        api: FakeApi,
        limits: Limits = DEFAULT_LIMITS,
        budget: TokenBudget | None = None,
    ) -> None:
        self.store = AgentStore(create_engine_for(url))
        self.model = ScriptedModel(script)
        self.service = AgentService(
            self.store, self.model, api, limits=limits, now=lambda: NOW, budget=budget
        )
        self.app = create_app(self.service)

    def client(self, user: str | None = "user-a") -> TestClient:
        self.app.dependency_overrides.clear()
        if user is not None:
            self.app.dependency_overrides[current_user] = lambda: user
        return TestClient(self.app)

    def conversation(self, user: str = "user-a") -> str:
        response = self.client(user).post("/v1/conversations", json=NEW_YORK)
        assert response.status_code == 201
        conversation_id: str = response.json()["id"]
        return conversation_id

    def say(self, conversation_id: str, text: str, user: str = "user-a") -> dict[str, Any]:
        response = self.client(user).post(
            f"/v1/conversations/{conversation_id}/messages", json={"text": text}
        )
        assert response.status_code == 200, response.text
        body: dict[str, Any] = response.json()
        return body


@pytest.fixture
def api() -> FakeApi:
    return FakeApi()


def error_code(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    assert set(response.json()) == {"error"}
    assert set(response.json()["error"]) == {"code", "message"}
    return code


# --- Conversations and the loop ---


def test_a_conversation_starts_empty(db_url, api):
    agent = Agent(db_url, [], api)

    created = agent.client().post("/v1/conversations", json=NEW_YORK)
    fetched = agent.client().get(f"/v1/conversations/{created.json()['id']}")

    assert created.status_code == 201
    assert created.json()["messages"] == [] and created.json()["pending_proposal"] is None
    assert created.json()["time_zone"] == "America/New_York"
    assert fetched.status_code == 200
    assert fetched.json() == {**created.json(), "created_at": fetched.json()["created_at"]}


def test_a_message_runs_the_loop_with_the_system_prompt_and_saves_the_exchange(db_url, api):
    agent = Agent(db_url, [call("list_open_issues", "{}"), answer("Two issues are open.")], api)
    conversation = agent.conversation()

    reply = agent.say(conversation, "What is open?")

    assert reply["reply"] == "Two issues are open."
    assert reply["stop_reason"] == "completed" and reply["proposal"] is None
    sent = agent.model.calls[0]
    assert sent.messages[0].role == "system" and sent.messages[0].content == system_prompt()
    assert sent.messages[1] == Message("system", current_date_line(NOW, "America/New_York"))
    # The run's 6,000 tokens less the first prompt's estimate (#247)
    assert sent.max_tokens == 6_000 - prompt_estimate(sent.messages, sent.tools, None)
    assert api.calls == [("list_open_issues", "user-a", 20)]
    shown = agent.client().get(f"/v1/conversations/{conversation}").json()["messages"]
    assert shown == [
        {"role": "user", "content": "What is open?"},
        {"role": "assistant", "content": "Two issues are open."},
    ]


def test_the_next_message_sends_the_whole_history_back(db_url, api):
    agent = Agent(db_url, [call("list_open_issues", "{}"), answer("Two."), answer("Yes.")], api)
    conversation = agent.conversation()
    agent.say(conversation, "What is open?")

    agent.say(conversation, "Is that all?")

    roles = [message.role for message in agent.model.calls[2].messages]
    # The prompt, the date line, the proposal state, then the history and the new message.
    assert roles == [
        "system",
        "system",
        "system",
        "user",
        "assistant",
        "tool",
        "assistant",
        "user",
    ]


def test_tool_calls_a_run_stopped_before_are_answered_so_the_history_stays_valid(db_url, api):
    from meeting_prep.agent.model import ModelResponse, ToolCall, Usage

    two = ModelResponse(
        None,
        (ToolCall("a", "list_open_issues", "{}"), ToolCall("b", "list_upcoming_events", "{}")),
        Usage(10, 5),
        "scripted",
        "tool_calls",
    )
    agent = Agent(
        db_url, [two, answer("ok")], api, limits=Limits(max_steps=1, max_total_tokens=6_000)
    )
    conversation = agent.conversation()

    assert agent.say(conversation, "Prepare.")["stop_reason"] == "max_steps"
    agent.say(conversation, "Go on.")

    history = agent.model.calls[1].messages
    answered = {m.tool_call_id: m.content for m in history if m.role == "tool"}
    assert set(answered) == {"a", "b"}
    assert json.loads(str(answered["b"]))["error"]["code"] == "not_run"


# --- The current date, in the user's time zone ---


@pytest.mark.parametrize(
    ("time_zone", "expected"),
    [
        ("America/New_York", "Wednesday 2026-11-18 16:00 in America/New_York (UTC-05:00)"),
        ("Asia/Kolkata", "Thursday 2026-11-19 02:30 in Asia/Kolkata (UTC+05:30)"),
        ("UTC", "Wednesday 2026-11-18 21:00 in UTC (UTC+00:00)"),
    ],
)
def test_each_run_tells_the_model_the_date_from_the_clock_in_the_conversations_zone(
    db_url, api, time_zone, expected
):
    agent = Agent(db_url, [answer("ok")], api)
    created = agent.client().post("/v1/conversations", json={"time_zone": time_zone})

    agent.say(created.json()["id"], "When is next Tuesday?")

    (sent,) = agent.model.calls
    assert sent.messages[1].content == f"Current date and time for the user: {expected}."
    assert PROMPT_VERSION == "system_v5"


def test_system_v1_is_chosen_by_the_constructor_and_runs_without_the_date_line(db_url, api):
    agent = Agent(db_url, [answer("ok")], api)
    agent.service = AgentService(
        agent.store, agent.model, api, now=lambda: NOW, prompt_version="system_v1"
    )
    agent.app = create_app(agent.service)
    conversation = agent.conversation()

    reply = agent.say(conversation, "When is next Tuesday?")

    (sent,) = agent.model.calls
    assert sent.messages[0].content == system_prompt("system_v1")
    assert [m.role for m in sent.messages] == ["system", "user"]  # no date line
    run = agent.store.get_run("user-a", reply["run_id"])
    assert run is not None and run["prompt_version"] == "system_v1"
    with pytest.raises(ValueError, match="prompt_version"):
        AgentService(agent.store, agent.model, api, prompt_version="system_v9")


def test_the_date_line_moves_with_the_clock_and_is_not_saved(db_url, api):
    clock = [NOW]
    agent = Agent(db_url, [answer("one"), answer("two")], api)
    agent.service.now = lambda: clock[0]
    conversation = agent.conversation()
    agent.say(conversation, "first")
    clock[0] = datetime(2026, 11, 24, 14, 0, tzinfo=UTC)  # Tuesday 09:00 in New York

    agent.say(conversation, "second")

    second = agent.model.calls[1].messages
    assert second[1].content is not None and "Tuesday 2026-11-24 09:00" in second[1].content
    # The prompt, the date line and the proposal state: the first run's line was not kept.
    assert [m.role for m in second].count("system") == 3
    shown = agent.client().get(f"/v1/conversations/{conversation}").json()
    assert [m["role"] for m in shown["messages"]] == ["user", "assistant", "user", "assistant"]


@pytest.mark.parametrize(
    "body",
    [
        {"time_zone": "Mars/Olympus_Mons"},
        {"time_zone": "../../etc/passwd"},
        {"time_zone": "EST +5"},
        {"time_zone": ""},
        {},
        {"time_zone": "UTC", "extra": 1},
    ],
    ids=["unknown zone", "path", "not a name", "empty", "missing", "extra field"],
)
def test_an_invalid_time_zone_is_400_and_creates_nothing(db_url, api, body):
    agent = Agent(db_url, [], api)

    response = agent.client().post("/v1/conversations", json=body)

    assert response.status_code == 400 and error_code(response) == "invalid_request"
    assert response.json()["error"]["message"].split(":")[0] in ("time_zone", "extra")


def test_another_users_conversation_is_still_404_with_its_time_zone(db_url, api):
    agent = Agent(db_url, [], api)
    conversation = agent.conversation("user-a")

    response = agent.client("user-b").get(f"/v1/conversations/{conversation}")

    assert response.status_code == 404 and error_code(response) == "not_found"
    assert "America/New_York" not in response.text


# --- Proposals and approvals ---


def proposed(agent: Agent, user: str = "user-a") -> tuple[str, dict[str, Any]]:
    conversation = agent.conversation(user)
    reply = agent.say(conversation, "Book the sprint 12 review.", user)
    assert reply["proposal"] is not None
    return conversation, reply["proposal"]


def test_propose_approve_execute(db_url, api):
    agent = Agent(db_url, propose(), api)
    conversation, proposal = proposed(agent)

    assert proposal["status"] == "pending" and proposal["conversation_id"] == conversation
    assert proposal["actions"] == [
        {
            "kind": REVIEW_MEETING,
            "arguments": MEETING,
            "operation": "POST /v1/review-meetings",
        }
    ]
    assert api.executed() == []  # proposing executes nothing
    fetched = agent.client().get(f"/v1/proposals/{proposal['id']}")
    assert fetched.status_code == 200 and fetched.json()["outcomes"] == []

    approved = agent.client().post(
        f"/v1/proposals/{proposal['id']}/approve", json={"proposal_hash": proposal["proposal_hash"]}
    )

    assert approved.status_code == 200
    assert approved.json()["status"] == "executed"
    assert approved.json()["outcomes"] == [
        {
            "index": 0,
            "kind": REVIEW_MEETING,
            "status": "succeeded",
            "detail": {"run_id": "3f9a1c0d7b2e", "status": "succeeded"},
        }
    ]
    assert api.executed() == [("user-a", proposal["id"])]
    pending = agent.client().get(f"/v1/conversations/{conversation}").json()["pending_proposal"]
    assert pending is None


def test_reject(db_url, api):
    agent = Agent(db_url, propose(), api)
    _, proposal = proposed(agent)
    path = f"/v1/proposals/{proposal['id']}"

    rejected = agent.client().post(f"{path}/reject")
    again = agent.client().post(f"{path}/reject")
    approve = agent.client().post(
        f"{path}/approve", json={"proposal_hash": proposal["proposal_hash"]}
    )

    assert rejected.status_code == again.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert approve.status_code == 409 and error_code(approve) == "proposal_rejected"
    assert api.executed() == []


def test_an_executed_proposal_cannot_be_rejected(db_url, api):
    agent = Agent(db_url, propose(), api)
    _, proposal = proposed(agent)
    path = f"/v1/proposals/{proposal['id']}"
    agent.client().post(f"{path}/approve", json={"proposal_hash": proposal["proposal_hash"]})

    response = agent.client().post(f"{path}/reject")

    assert response.status_code == 409 and error_code(response) == "proposal_not_pending"


def test_a_stale_hash_is_refused(db_url, api):
    agent = Agent(db_url, propose(), api)
    _, proposal = proposed(agent)

    response = agent.client().post(
        f"/v1/proposals/{proposal['id']}/approve", json={"proposal_hash": "0" * 64}
    )

    assert response.status_code == 409 and error_code(response) == "stale_proposal"
    assert api.executed() == []
    assert agent.client().get(f"/v1/proposals/{proposal['id']}").json()["status"] == "pending"


def test_a_changed_proposal_supersedes_the_old_one_and_needs_its_own_approval(db_url, api):
    later = {**MEETING, "end": "2026-11-20T16:00:00-05:00"}
    agent = Agent(db_url, [*propose(), *propose(later, id="call-2")], api)
    conversation, first = proposed(agent)

    second = agent.say(conversation, "Make it an hour.")["proposal"]
    old = agent.client().post(
        f"/v1/proposals/{first['id']}/approve", json={"proposal_hash": first["proposal_hash"]}
    )

    assert second["id"] != first["id"] and second["proposal_hash"] != first["proposal_hash"]
    assert second["supersedes"] == first["id"]
    assert agent.client().get(f"/v1/proposals/{first['id']}").json()["status"] == "superseded"
    assert old.status_code == 409 and error_code(old) == "proposal_superseded"
    assert api.executed() == []
    new = agent.client().post(
        f"/v1/proposals/{second['id']}/approve", json={"proposal_hash": second["proposal_hash"]}
    )
    assert new.json()["status"] == "executed"
    assert api.executed() == [("user-a", second["id"])]


def test_execute_without_an_approval_is_refused(db_url, api):
    agent = Agent(db_url, propose(), api)
    _, proposal = proposed(agent)

    with pytest.raises(AgentError) as error:
        asyncio.run(agent.service.execute("user-a", proposal["id"]))

    assert error.value.code == "approval_required"
    assert api.executed() == []


def test_a_retry_after_the_stored_proposal_changed_is_refused(db_url, api):
    from sqlalchemy import update

    from meeting_prep.db.tables.agent import ProposalRow

    agent = Agent(db_url, propose(), api)
    _, proposal = proposed(agent)
    body = {"proposal_hash": proposal["proposal_hash"]}
    api.failures["execute"] = ApiError("provider_unavailable", "down")
    agent.client().post(f"/v1/proposals/{proposal['id']}/approve", json=body)
    # Someone changes the approved proposal's actions in the database.
    changed = [{"kind": REVIEW_MEETING, "arguments": {**MEETING, "title": "Something else"}}]
    with agent.store.engine.begin() as connection:
        connection.execute(
            update(ProposalRow).where(ProposalRow.id == proposal["id"]).values(actions=changed)
        )

    with pytest.raises(AgentError) as error:
        asyncio.run(agent.service.execute("user-a", proposal["id"]))

    assert error.value.code == "approval_required"
    assert len(api.executed()) == 1  # only the first, failed call


def test_an_approval_matches_only_its_proposal_hash_and_user():
    actions = (Action(REVIEW_MEETING, MEETING),)
    digest = proposal_hash("user-a", actions)
    from meeting_prep.agent.proposals import Proposal

    proposal = Proposal("p1", "user-a", "c1", actions, digest, "approved", NOW)
    good = Approval("a1", "p1", digest, "user-a", NOW)

    assert approval_matches(good, proposal, "user-a")
    assert not approval_matches(None, proposal, "user-a")
    assert not approval_matches(Approval("a1", "p2", digest, "user-a", NOW), proposal, "user-a")
    assert not approval_matches(Approval("a1", "p1", "0" * 64, "user-a", NOW), proposal, "user-a")
    assert not approval_matches(Approval("a1", "p1", digest, "user-b", NOW), proposal, "user-b")
    changed = Proposal("p1", "user-a", "c1", (Action(REVIEW_MEETING, {}),), digest, "approved", NOW)
    assert not approval_matches(good, changed, "user-a")  # contents no longer match the hash


def test_the_hash_is_sha256_over_the_canonical_json():
    actions = (Action(REVIEW_MEETING, {"b": 1, "a": "é"}),)

    assert (
        canonical_json("user-a", actions)
        == (
            '{"actions":[{"arguments":{"a":"é","b":1},"kind":"create_review_meeting"}],'
            '"user_id":"user-a"}'
        ).encode()
    )
    assert len(proposal_hash("user-a", actions)) == 64


def test_a_failed_execute_keeps_the_approval_and_approving_again_retries(db_url, api):
    agent = Agent(db_url, propose(), api)
    _, proposal = proposed(agent)
    body = {"proposal_hash": proposal["proposal_hash"]}
    api.failures["execute"] = ApiError("provider_unavailable", "down", may_have_applied=True)

    failed = agent.client().post(f"/v1/proposals/{proposal['id']}/approve", json=body)
    retried = agent.client().post(f"/v1/proposals/{proposal['id']}/approve", json=body)

    assert failed.status_code == 502 and error_code(failed) == "execution_failed"
    assert "may have been partly applied" in failed.json()["error"]["message"]
    assert retried.status_code == 200 and retried.json()["status"] == "executed"
    assert len(api.executed()) == 2  # the failed call, then the retry


# --- Locks ---


class SlowApi(FakeApi):
    """Execute waits, so a second approval arrives while the first holds the lock."""

    def __init__(self) -> None:
        super().__init__()
        self.locks_seen: list[int] = []
        self.service: AgentService | None = None

    async def execute(self, user, proposal, approval):
        assert self.service is not None
        await asyncio.sleep(0.05)
        self.locks_seen.append(self.service.lock_count())
        return await super().execute(user, proposal, approval)


def test_the_lock_map_is_empty_after_concurrent_requests_finish(db_url):
    api = SlowApi()
    seen: list[int] = []

    async def slow_answer(sent: Any) -> Any:
        await asyncio.sleep(0.05)  # the second message waits for the conversation's lock
        seen.append(agent.service.lock_count())
        return answer("Done.")

    # A budget roomy enough for two runs at once: this test is about the lock map.
    roomy = TokenBudget(BudgetLimits(10**6, 10**7, 10**6, 6_000))
    agent = Agent(db_url, [*propose(), slow_answer, answer("Also done.")], api, budget=roomy)
    api.service = agent.service
    conversation, proposal = proposed(agent)

    async def two_messages() -> Any:
        return await asyncio.gather(
            agent.service.send_message("user-a", conversation, "one"),
            agent.service.send_message("user-a", conversation, "two"),
        )

    async def two_approvals() -> Any:
        return await asyncio.gather(
            agent.service.approve("user-a", proposal["id"], proposal["proposal_hash"]),
            agent.service.approve("user-a", proposal["id"], proposal["proposal_hash"]),
        )

    replies = asyncio.run(two_messages())
    after_messages = agent.service.lock_count()
    approvals = asyncio.run(two_approvals())

    assert [r.text for r in replies] == ["Done.", "Also done."]
    assert approvals[0] == approvals[1]  # the second returned the stored outcome
    assert len(api.executed()) == 1
    # While each pair ran, holder and waiter shared one lock; then it was gone.
    assert seen == [1] and api.locks_seen == [1]
    assert after_messages == 0
    assert agent.service.lock_count() == 0


# --- Restart ---


def test_a_pending_approval_survives_a_restart_and_is_never_executed_twice(db_url, api):
    first = Agent(db_url, propose(), api)
    _, proposal = proposed(first)
    body = {"proposal_hash": proposal["proposal_hash"]}

    restarted = Agent(db_url, [], api)  # a new process on the same database
    pending = restarted.client().get(f"/v1/proposals/{proposal['id']}")
    approved = restarted.client().post(f"/v1/proposals/{proposal['id']}/approve", json=body)
    again = (
        Agent(db_url, [], api).client().post(f"/v1/proposals/{proposal['id']}/approve", json=body)
    )

    assert pending.json()["status"] == "pending"
    assert approved.json()["status"] == "executed"
    assert again.status_code == 200 and again.json() == approved.json()  # the stored outcome
    assert len(api.executed()) == 1


# --- Execution records ---


def test_a_failed_run_is_explained_by_its_record_and_holds_no_secrets(db_url, api):
    script: list[ScriptStep] = [
        call("read_document", json.dumps({"path": "/reviews/notes.md"}), id="read"),
        call("delete_everything", "{}", id="unknown"),
        call("list_open_issues", json.dumps({"limit": 500}), id="bad"),
        ModelError("the model request failed (InternalServerError, 500)"),
    ]
    agent = Agent(db_url, script, api)
    conversation = agent.conversation()

    reply = agent.say(conversation, "My Trello token is tok-SECRET-999; prepare the review.")
    record = agent.store.get_run("user-a", reply["run_id"])

    assert reply["stop_reason"] == "model_error" and reply["reply"] is None
    assert record is not None
    assert record["stop_reason"] == "model_error"
    assert record["error"] == "the model request failed (InternalServerError, 500)"
    assert (record["model"], record["prompt_version"], record["model_calls"]) == (
        "scripted",
        "system_v5",
        3,
    )
    assert (record["prompt_tokens"], record["completion_tokens"]) == (30, 15)
    assert [step["tool"] for step in record["steps"]] == [
        "read_document",
        "delete_everything",
        "list_open_issues",
    ]
    assert record["steps"][0]["result"]["content"] == "<18 characters>"
    assert [d["decision"] for d in record["policy_decisions"]] == [
        "refused_unknown_tool",
        "rejected_arguments",
    ]
    assert record["policy_decisions"][1]["problems"][0]["loc"] == ["limit"]
    assert record["started_at"] <= record["ended_at"]
    text = json.dumps(record, default=str)
    for secret in ("tok-SECRET-999", FakeApi.token, "ship it", "500}"):
        assert secret not in text


def test_a_proposal_is_recorded_as_a_policy_decision(db_url, api):
    agent = Agent(db_url, propose(), api)
    conversation = agent.conversation()

    reply = agent.say(conversation, "Book it.")
    record = agent.store.get_run("user-a", reply["run_id"])

    assert record is not None
    assert record["policy_decisions"] == [
        {
            "decision": "approval_required",
            "proposal_id": reply["proposal"]["id"],
            "proposal_hash": reply["proposal"]["proposal_hash"],
            "superseded": None,
        }
    ]


# --- The run's token cap covers each call's prompt (#247) ---


def test_a_scenario_1_run_at_its_measured_size_is_unchanged(db_url, api):
    """`job_scenario_1_full` run 2 in the #207 evaluation: 4,123 tokens in, 661 out."""
    script: list[ScriptStep] = [
        call("list_upcoming_events", "{}", id="events", prompt=1_103, completion=200),
        call("propose_review_meeting", json.dumps(MEETING), prompt=1_350, completion=250),
        answer("Here is the Sprint 12 review.", prompt=1_670, completion=211),
    ]
    agent = Agent(db_url, script, api)

    reply = agent.say(agent.conversation(), "Prepare the Sprint 12 review.")
    record = agent.store.get_run("user-a", reply["run_id"])

    assert reply["stop_reason"] == "completed" and reply["proposal"]["status"] == "pending"
    sent = [c.max_tokens for c in agent.model.calls]
    assert all(limit > used for limit, used in zip(sent, (200, 250, 211), strict=True))
    assert record is not None and record["stop_reason"] == "completed"
    assert (record["prompt_tokens"], record["completion_tokens"]) == (4_123, 661)


def test_a_run_that_would_pass_the_cap_stops_with_token_limit_and_is_saved(db_url, api):
    """`job_scenario_1_next` run 1 in #207: 4 calls, 6,677 tokens of a 6,000 cap."""
    script: list[ScriptStep] = [
        call("list_upcoming_events", "{}", id="events", prompt=1_103, completion=200),
        call("list_open_issues", "{}", id="issues", prompt=1_300, completion=200),
        call("list_open_issues", "{}", id="again", prompt=1_600, completion=200),
        answer("never sent", prompt=1_901, completion=173),
    ]
    agent = Agent(db_url, script, api)

    reply = agent.say(agent.conversation(), "Prepare my next review.")
    record = agent.store.get_run("user-a", reply["run_id"])

    assert reply["stop_reason"] == "token_limit" and reply["reply"] is None
    assert len(agent.model.calls) == 3  # the fourth prompt could not fit in what was left
    assert record is not None and record["stop_reason"] == "token_limit"
    assert (record["prompt_tokens"], record["completion_tokens"]) == (4_003, 600)
    assert record["prompt_tokens"] + record["completion_tokens"] <= DEFAULT_LIMITS.max_total_tokens
    assert record["model_calls"] == 3 and len(record["steps"]) == 3


# --- Isolation ---


def test_user_b_cannot_read_or_act_on_user_as_conversation_or_proposal(db_url, api):
    agent = Agent(db_url, propose(), api)
    conversation, proposal = proposed(agent, "user-a")
    b = agent.client("user-b")
    body = {"proposal_hash": proposal["proposal_hash"]}

    responses = [
        b.get(f"/v1/conversations/{conversation}"),
        b.post(f"/v1/conversations/{conversation}/messages", json={"text": "hi"}),
        b.get(f"/v1/proposals/{proposal['id']}"),
        b.post(f"/v1/proposals/{proposal['id']}/approve", json=body),
        b.post(f"/v1/proposals/{proposal['id']}/reject"),
    ]

    assert [r.status_code for r in responses] == [404] * 5
    assert {error_code(r) for r in responses} == {"not_found"}
    assert len(agent.model.calls) == 2  # only A's run called the model
    assert api.executed() == []
    a = agent.client("user-a").get(f"/v1/proposals/{proposal['id']}")
    assert a.json()["status"] == "pending"
    stored = agent.store.pending_proposal("user-a", conversation)
    assert stored is not None and stored.run_id is not None
    assert agent.store.get_run("user-b", stored.run_id) is None  # nor A's run record


def test_tools_read_only_the_signed_in_users_data(db_url, api):
    agent = Agent(db_url, [call("list_open_issues", "{}"), answer("One.")], api)
    conversation = agent.conversation("user-b")

    agent.say(conversation, "What is open?", "user-b")

    assert api.calls == [("list_open_issues", "user-b", 20)]


# --- HTTP errors ---

ENDPOINTS = [
    ("post", "/v1/conversations", {"time_zone": "UTC"}),
    ("get", "/v1/conversations/c1", None),
    ("post", "/v1/conversations/c1/messages", {"text": "hi"}),
    ("get", "/v1/proposals/p1", None),
    ("post", "/v1/proposals/p1/approve", {"proposal_hash": "a" * 64}),
    ("post", "/v1/proposals/p1/reject", None),
]


@pytest.mark.parametrize(("method", "path", "body"), ENDPOINTS)
def test_every_endpoint_is_401_without_a_signed_in_user(db_url, api, method, path, body):
    response = Agent(db_url, [], api).client(None).request(method, path, json=body)

    assert response.status_code == 401 and error_code(response) == "unauthorized"


@pytest.mark.parametrize(("method", "path", "body"), ENDPOINTS[1:])
def test_an_unknown_id_is_404(db_url, api, method, path, body):
    response = Agent(db_url, [], api).client().request(method, path, json=body)

    assert response.status_code == 404 and error_code(response) == "not_found"


@pytest.mark.parametrize(
    ("path", "body", "field"),
    [
        ("messages", {"text": ""}, "text"),
        ("messages", {"text": "hi", "user": "user-b"}, "user"),
        ("messages", None, "body"),
        ("approve", {"proposal_hash": "not-a-hash"}, "proposal_hash"),
        ("approve", {}, "proposal_hash"),
    ],
)
def test_an_invalid_body_is_400_and_names_the_field(db_url, api, path, body, field):
    agent = Agent(db_url, [], api)
    conversation = agent.conversation()
    url = (
        f"/v1/conversations/{conversation}/messages"
        if path == "messages"
        else "/v1/proposals/p1/approve"
    )

    response = agent.client().post(url, json=body)

    assert response.status_code == 400 and error_code(response) == "invalid_request"
    assert response.json()["error"]["message"].startswith(f"{field}: ")
    assert agent.model.calls == []


def test_a_body_that_is_not_json_is_400(db_url, api):
    agent = Agent(db_url, [], api)
    conversation = agent.conversation()

    response = agent.client().post(
        f"/v1/conversations/{conversation}/messages",
        content=b"{not json",
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["message"].startswith("body: ")


def test_an_unknown_route_and_method_use_our_error_body(db_url, api):
    client = Agent(db_url, [], api).client()

    missing, wrong = client.get("/v1/nothing"), client.delete("/v1/conversations")

    assert missing.status_code == 404 and error_code(missing) == "route_not_found"
    assert wrong.status_code == 405 and error_code(wrong) == "method_not_allowed"
