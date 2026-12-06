"""The two deterministic agent cases the other agent tests do not cover (team plan, row D).

Clarification, and a provider error reaching the model through a tool. Like the
rest of the agent tests, they run the real service and app on a SQLite database,
with the scripted model and the fake API: no network, no live model. TESTING.md
maps every deterministic case to its test.
"""

import json
from typing import Any

import pytest

from meeting_prep.agent.api_client import ApiError
from meeting_prep.agent.model import ScriptStep
from meeting_prep.db import upgrade
from tests.fake_api import FakeApi
from tests.test_agent_app import MEETING, Agent, answer, call

QUESTION = "Which review do you mean: Sprint 12 or Sprint 13?"


@pytest.fixture
def db_url(tmp_path) -> str:
    url = f"sqlite:///{tmp_path / 'agent.sqlite3'}"
    upgrade(url)
    return url


@pytest.fixture
def api() -> FakeApi:
    return FakeApi()


def test_clarification_asks_first_and_proposes_only_after_the_answer(db_url, api):
    agent = Agent(
        db_url,
        [
            answer(QUESTION),
            call("propose_review_meeting", json.dumps(MEETING), id="call-1"),
            answer("Here is the Sprint 12 review. Approve it to go ahead."),
        ],
        api,
    )
    conversation = agent.conversation()

    asked = agent.say(conversation, "Prepare the review.")

    assert asked["reply"] == QUESTION
    assert asked["stop_reason"] == "completed"
    assert asked["proposal"] is None
    pending = agent.client().get(f"/v1/conversations/{conversation}").json()["pending_proposal"]
    assert pending is None
    assert api.executed() == []

    answered = agent.say(conversation, "Sprint 12")

    assert answered["proposal"] is not None
    assert answered["proposal"]["status"] == "pending"
    assert answered["proposal"]["actions"][0]["arguments"]["title"] == MEETING["title"]
    assert api.executed() == []  # proposed, still not executed: approval comes first
    history = [(m.role, m.content) for m in agent.model.calls[1].messages]
    assert ("user", "Prepare the review.") in history
    assert ("assistant", QUESTION) in history
    assert ("user", "Sprint 12") in history


def test_a_provider_error_through_a_tool_reaches_the_model_and_nothing_is_written(db_url, api):
    api.failures["list_open_issues"] = ApiError(
        "provider_unavailable", "The issue tracker could not be reached."
    )
    agent = Agent(
        db_url,
        [
            call("list_open_issues", "{}", id="call-1"),
            answer("The issue tracker is unavailable right now. Try again in a few minutes."),
        ],
        api,
    )
    conversation = agent.conversation()

    reply = agent.say(conversation, "What is open?")

    assert reply["reply"].startswith("The issue tracker is unavailable")
    assert reply["stop_reason"] == "completed"
    assert reply["proposal"] is None
    assert api.executed() == []
    tool_results = [
        json.loads(str(m.content)) for m in agent.model.calls[1].messages if m.role == "tool"
    ]
    assert len(tool_results) == 1
    assert tool_results[0]["error"]["code"] == "provider_unavailable"
    # The run record explains the failure by its code, so it can be diagnosed later.
    record = agent.store.get_run("user-a", reply["run_id"])
    assert record is not None
    assert "provider_unavailable" in json.dumps(record, default=str)


# --- A reply asks for approval only when a pending proposal exists (#199) ---


def _executed(agent: Agent, conversation: str) -> dict[str, Any]:
    proposal = agent.say(conversation, "Prepare the Sprint 12 review.")["proposal"]
    approved = agent.client().post(
        f"/v1/proposals/{proposal['id']}/approve",
        json={"proposal_hash": proposal["proposal_hash"]},
    )
    assert approved.json()["status"] == "executed"
    view: dict[str, Any] = proposal
    return view


def _first_run(meeting: dict[str, Any] = MEETING) -> list[ScriptStep]:
    return [
        call("propose_review_meeting", json.dumps(meeting), id="call-1"),
        answer("Here is the Sprint 12 review. Approve it to go ahead."),
    ]


def test_a_reply_that_asks_for_approval_without_a_proposal_is_replaced(db_url, api):
    """Darsh's staging run f4429ea476c0: approval asked for, no proposal made."""
    agent = Agent(
        db_url,
        [*_first_run(), answer("Here is the Sprint 12 review again. Approve it to go ahead.")],
        api,
    )
    conversation = agent.conversation()
    _executed(agent, conversation)

    again = agent.say(conversation, "Prepare the Sprint 12 review.")

    assert again["proposal"] is None
    assert "approve" not in again["reply"].lower()
    assert "no proposal" in again["reply"].lower()
    saved = agent.client().get(f"/v1/conversations/{conversation}").json()["messages"]
    assert saved[-1]["content"] == again["reply"]  # the model sees what the user saw
    assert len(api.executed()) == 1


def test_repeating_an_executed_proposal_says_it_is_done_with_its_outcomes(db_url, api):
    agent = Agent(
        db_url,
        [
            *_first_run(),
            call("propose_review_meeting", json.dumps(MEETING), id="call-2"),
            answer("Here is the Sprint 12 review. Approve it to go ahead."),
        ],
        api,
    )
    conversation = agent.conversation()
    first = _executed(agent, conversation)

    again = agent.say(conversation, "Prepare the Sprint 12 review.")

    assert again["proposal"] is None
    assert (
        agent.client().get(f"/v1/conversations/{conversation}").json()["pending_proposal"] is None
    )
    reply = again["reply"]
    assert "already" in reply and MEETING["title"] in reply
    assert first["id"] not in reply and "3f9a1c0d7b2e" not in reply  # no raw IDs (#210)
    assert "approve" not in reply.lower()
    tool_result = json.loads(agent.model.calls[-1].messages[-1].content or "")
    assert tool_result["untrusted_data"]["content"]["status"] == "already_executed"
    assert len(api.executed()) == 1


def test_a_changed_repeat_is_a_new_pending_proposal(db_url, api):
    changed = {**MEETING, "agenda": ["Open bugs", "Release"]}
    agent = Agent(
        db_url,
        [
            *_first_run(),
            call("propose_review_meeting", json.dumps(changed), id="call-2"),
            answer("Here is the updated review. Approve it to go ahead."),
        ],
        api,
    )
    conversation = agent.conversation()
    _executed(agent, conversation)

    again = agent.say(conversation, "Add the release to the agenda.")

    assert again["proposal"] is not None and again["proposal"]["status"] == "pending"
    assert again["reply"] == "Here is the updated review. Approve it to go ahead."


# --- Clear replies after a question or a repeat (#210) ---

QUESTION_210 = (
    "Could you confirm: 1. End time 2. Title? Once I have those details I'll prepare the proposal."
)


@pytest.mark.parametrize(
    "text",
    [
        QUESTION_210,
        "Please confirm the start time.",
        "What end time should I use? Once I have it, I'll prepare the proposal for your approval.",
        "Should the agenda include the release? After you confirm, I will propose the meeting.",
        "Which title should I use? Once you confirm, I'll prepare the proposal for you.",
        "There are 2 open issues: Release checklist and Fix login.",
    ],
)
def test_a_question_or_an_answer_reaches_the_user_unchanged(db_url, api, text):
    agent = Agent(db_url, [answer(text)], api)

    reply = agent.say(agent.conversation(), "Prepare our sprint review for tomorrow at 3pm.")

    assert reply["reply"] == text and reply["proposal"] is None


@pytest.mark.parametrize(
    "text",
    [
        "Here is the Sprint 12 review. Approve it to go ahead.",
        "Please approve the proposal above.",
        "Do you approve this meeting?",
        "Confirm the proposal and nothing else changes until then.",
    ],
)
def test_a_reply_asking_to_approve_a_proposal_that_does_not_exist_is_replaced(db_url, api, text):
    agent = Agent(db_url, [answer(text)], api)

    reply = agent.say(agent.conversation(), "Prepare the review.")

    assert reply["proposal"] is None
    assert reply["reply"] != text and "no proposal" in reply["reply"].lower()


def test_the_repeat_of_an_executed_meeting_names_it_and_links_it_like_the_result_card(db_url, api):
    api.detail = {
        "issue": {"id": "5f9a1c0d7b2e4a6c8e0f1a2b"},
        "event": {"id": "evt-77", "start": MEETING["start"], "end": MEETING["end"]},
        "agenda": {"path": "/reviews/sprint-12-review.md"},
    }
    agent = Agent(
        db_url,
        [
            *_first_run(),
            call("propose_review_meeting", json.dumps(MEETING), id="call-2"),
            answer("Done before."),
        ],
        api,
    )
    conversation = agent.conversation()
    first = _executed(agent, conversation)

    reply = agent.say(conversation, "Prepare the Sprint 12 review.")["reply"]

    assert reply == (
        'This meeting already exists, so nothing new was proposed: "Sprint 12 review", '
        "Fri 20 Nov 2026, 15:00 to 15:30 (UTC-05:00). "
        "Trello card: https://trello.com/c/5f9a1c0d7b2e4a6c8e0f1a2b. "
        "Calendar: https://calendar.google.com/calendar/r/day/2026/11/20. "
        "Agenda: /agenda?path=/reviews/sprint-12-review.md."
    )
    assert first["id"] not in reply and "evt-77" not in reply


def test_without_an_end_time_the_proposal_is_one_hour_and_says_so(db_url, api):
    no_end = {key: value for key, value in MEETING.items() if key != "end"}
    agent = Agent(
        db_url,
        [
            call("propose_review_meeting", json.dumps(no_end), id="call-1"),
            answer("Here is the Sprint 12 review. Approve it to go ahead."),
        ],
        api,
    )

    reply = agent.say(agent.conversation(), "Prepare the Sprint 12 review on Friday at 3pm.")

    assert reply["proposal"]["actions"][0]["arguments"]["end"] == "2026-11-20T16:00:00-05:00"
    assert reply["reply"] == (
        "Here is the Sprint 12 review. Approve it to go ahead. "
        "No end time was given, so the meeting is 1 hour, until 16:00. "
        "Tell me if you want a different end time."
    )
    tool_result = json.loads(agent.model.calls[-1].messages[-1].content or "")
    assert tool_result["untrusted_data"]["content"]["end_defaulted"] is True


def test_a_reply_that_already_says_one_hour_is_not_repeated(db_url, api):
    no_end = {key: value for key, value in MEETING.items() if key != "end"}
    text = "Here is the review, 15:00 to 16:00 (1 hour, since no end time was given)."
    agent = Agent(
        db_url, [call("propose_review_meeting", json.dumps(no_end), id="call-1"), answer(text)], api
    )

    assert agent.say(agent.conversation(), "Prepare it.")["reply"] == text


def test_the_service_runs_system_v3_which_defaults_the_end_time():
    from meeting_prep.agent.service import PROMPT_VERSION, PROMPT_VERSIONS, system_prompt

    assert PROMPT_VERSION == "system_v3"
    assert PROMPT_VERSIONS == ("system_v1", "system_v2", "system_v3")
    assert "1 hour" in system_prompt("system_v3")
    assert "1 hour" not in system_prompt("system_v2")  # the evaluated prompts are unchanged
