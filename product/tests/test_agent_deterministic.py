"""The two deterministic agent cases the other agent tests do not cover (team plan, row D).

Clarification, and a provider error reaching the model through a tool. Like the
rest of the agent tests, they run the real service and app on a SQLite database,
with the scripted model and the fake API: no network, no live model. TESTING.md
maps every deterministic case to its test.
"""

import asyncio
import json
from typing import Any

import pytest

from meeting_prep.agent.api_client import ApiError, OpenIssue, UpcomingEvent
from meeting_prep.agent.app import create_app
from meeting_prep.agent.model import (
    ModelError,
    ModelRateLimited,
    ModelResponse,
    ScriptedCall,
    ScriptStep,
)
from meeting_prep.agent.service import AgentService
from meeting_prep.db import upgrade
from tests.fake_api import FakeApi
from tests.test_agent_app import MEETING, NOW, Agent, answer, call

QUESTION = "Which review do you mean: Sprint 12 or Sprint 13?"
COULD_NOT_PREPARE = "I could not prepare the meeting this time. Please try again in a minute."
CORRECTION = (
    "No pending proposal exists. Call propose_review_meeting, or answer without asking for "
    "approval."
)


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
    wrong = answer("Here is the Sprint 12 review again. Approve it to go ahead.")
    agent = Agent(db_url, [*_first_run(), wrong, wrong], api)
    conversation = agent.conversation()
    _executed(agent, conversation)

    again = agent.say(conversation, "Prepare the Sprint 12 review.")

    assert again["proposal"] is None
    assert "approve" not in again["reply"].lower()
    assert again["reply"] == COULD_NOT_PREPARE  # corrected once in the run, then plain (#212)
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
    agent = Agent(db_url, [answer(text), answer(text)], api)

    reply = agent.say(agent.conversation(), "Prepare the review.")

    assert reply["proposal"] is None
    assert reply["reply"] == COULD_NOT_PREPARE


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


@pytest.mark.parametrize("said", ["1\u2011hour", "one\u00a0hour", "60-minute", "60 minutes"])
def test_one_hour_is_recognized_however_the_model_writes_it(db_url, api, said):
    no_end = {key: value for key, value in MEETING.items() if key != "end"}
    text = f"Here is the review, a {said} meeting since no end time was given."
    agent = Agent(
        db_url, [call("propose_review_meeting", json.dumps(no_end), id="call-1"), answer(text)], api
    )

    assert agent.say(agent.conversation(), "Prepare it.")["reply"] == text


def test_a_reply_that_already_offers_another_end_time_is_not_offered_it_twice(db_url, api):
    """#275: the reply ended with the model's offer and then ours."""
    no_end = {key: value for key, value in MEETING.items() if key != "end"}
    text = "Here is the review. Let me know if you'd like to adjust the end time."
    agent = Agent(
        db_url, [call("propose_review_meeting", json.dumps(no_end), id="call-1"), answer(text)], api
    )

    assert agent.say(agent.conversation(), "Prepare it.")["reply"] == (
        f"{text} No end time was given, so the meeting is 1 hour, until 16:00."
    )


# --- The calendar check on a new proposal (#275) ---

# MEETING is Friday 2026-11-20, 15:00 to 15:30 in New York: 20:00 to 20:30 UTC.
PROPOSED = "Here is the Sprint 12 review."


def busy(*times: tuple[str, str]) -> list[UpcomingEvent]:
    return [
        UpcomingEvent(f"evt-{n}", f"Secret title {n}", start, end)
        for n, (start, end) in enumerate(times)
    ]


def proposing(
    db_url: str, api: FakeApi, meeting: dict[str, Any] = MEETING, text: str = PROPOSED
) -> Agent:
    script = [call("propose_review_meeting", json.dumps(meeting), id="call-1"), answer(text)]
    return Agent(db_url, script, api)


def test_a_proposal_that_overlaps_an_event_says_when(db_url, api):
    api.events["user-a"] = busy(("2026-11-20T20:15:00Z", "2026-11-20T21:00:00Z"))
    agent = proposing(db_url, api)
    conversation = agent.conversation()

    reply = agent.say(conversation, "Prepare the Sprint 12 review.")

    assert reply["proposal"]["status"] == "pending"  # a warning, never a refusal
    assert reply["reply"] == (
        f"{PROPOSED}\n\nThis overlaps an event already in your calendar: "
        "Fri 20 Nov 2026, 15:15 to 16:00 (UTC-05:00). "
        "You can still approve it, or tell me another time."
    )
    # What the user saw is what the conversation keeps.
    saved = agent.client().get(f"/v1/conversations/{conversation}").json()["messages"]
    assert saved[-1]["content"] == reply["reply"]
    # Anyone can send an invitation, so its title never enters the agent's own words.
    assert "Secret title" not in json.dumps(saved)


def test_several_overlaps_are_counted_and_the_first_three_listed(db_url, api):
    api.events["user-a"] = busy(*[("2026-11-20T20:00:00Z", "2026-11-20T20:30:00Z")] * 5)

    reply = proposing(db_url, api)
    text = reply.say(reply.conversation(), "Prepare it.")["reply"]

    assert "This overlaps 5 events already in your calendar: " in text
    assert text.count("15:00 to 15:30") == 3 and "and 2 more" in text


@pytest.mark.parametrize(
    "times",
    [
        ("2026-11-20T19:00:00Z", "2026-11-20T20:00:00Z"),
        ("2026-11-20T15:30:00-05:00", "2026-11-20T16:00:00-05:00"),
        ("2026-11-20", "2026-11-21"),
    ],
    ids=["ends as it starts", "starts as it ends", "not a time with an offset"],
)
def test_an_event_that_does_not_overlap_adds_nothing(db_url, api, times):
    api.events["user-a"] = busy(times)
    agent = proposing(db_url, api)

    assert agent.say(agent.conversation(), "Prepare it.")["reply"] == PROPOSED
    # The calendar is read as the signed-in user, only as far as the meeting.
    assert [c for c in api.calls if c[0] == "list_upcoming_events"] == [
        ("list_upcoming_events", "user-a", 2)
    ]


def test_a_calendar_that_cannot_be_read_keeps_the_proposal_and_says_so(db_url, api):
    api.failures["list_upcoming_events"] = ApiError("provider_unavailable", "calendar is down")
    agent = proposing(db_url, api)

    reply = agent.say(agent.conversation(), "Prepare it.")

    assert reply["proposal"]["status"] == "pending"
    assert reply["reply"] == f"{PROPOSED}\n\nI could not check your calendar for conflicts."


def test_a_slow_calendar_does_not_hold_up_the_reply(db_url, api, monkeypatch):
    async def never(user: str, days: int) -> list[UpcomingEvent]:
        await asyncio.sleep(60)
        return []

    monkeypatch.setattr("meeting_prep.agent.service.CALENDAR_CHECK_SECONDS", 0.01)
    monkeypatch.setattr(api, "list_upcoming_events", never)
    agent = proposing(db_url, api)

    reply = agent.say(agent.conversation(), "Prepare it.")["reply"]

    assert reply == f"{PROPOSED}\n\nI could not check your calendar for conflicts."


def test_a_meeting_beyond_the_calendar_read_says_it_was_not_checked(db_url, api):
    far = {**MEETING, "start": "2027-03-05T15:00:00-05:00", "end": "2027-03-05T15:30:00-05:00"}
    agent = proposing(db_url, api, far)

    reply = agent.say(agent.conversation(), "Prepare it.")["reply"]

    assert "I can only check your calendar 60 days ahead" in reply
    assert not [c for c in api.calls if c[0] == "list_upcoming_events"]


def test_a_later_message_about_the_same_proposal_does_not_check_again(db_url, api):
    api.events["user-a"] = busy(("2026-11-20T20:00:00Z", "2026-11-20T20:30:00Z"))
    agent = proposing(db_url, api)
    agent.model.script.append(answer("It has one agenda item."))
    conversation = agent.conversation()
    agent.say(conversation, "Prepare it.")

    assert agent.say(conversation, "What is on it?")["reply"] == "It has one agenda item."


# --- A run that stops after it proposed, before it wrote a reply (#275) ---

READY = (
    'The proposal is ready: "Sprint 12 review", Fri 20 Nov 2026, 15:00 to 15:30 (UTC-05:00). '
    "Use the Approve or Reject buttons on the review card; nothing changes until you approve."
)


def out_of_room(db_url: str, api: FakeApi, meeting: dict[str, Any] = MEETING) -> Agent:
    """The proposal is made, and what is left of 6,000 tokens cannot fit the closing reply."""
    script: list[ScriptStep] = [
        call("list_open_issues", "{}", id="issues", prompt=1_600, completion=300),
        call("propose_review_meeting", json.dumps(meeting), prompt=2_300, completion=500),
        answer("never sent"),
    ]
    return Agent(db_url, script, api)


def test_out_of_room_after_proposing_the_reply_still_warns_of_a_conflict(db_url, api):
    """Found on staging: a board with long titles showed an error, and no warning."""
    api.events["user-a"] = busy(("2026-11-20T20:00:00Z", "2026-11-20T21:00:00Z"))
    agent = out_of_room(db_url, api)
    conversation = agent.conversation()

    reply = agent.say(conversation, "Prepare the Sprint 12 review.")

    assert len(agent.model.calls) == 2 and reply["stop_reason"] == "token_limit"
    assert reply["proposal"]["status"] == "pending"
    assert reply["reply"] == (
        f"{READY}\n\nThis overlaps an event already in your calendar: "
        "Fri 20 Nov 2026, 15:00 to 16:00 (UTC-05:00). "
        "You can still approve it, or tell me another time."
    )
    # Reopening the chat shows the same reply, and the next turn's history has it.
    saved = agent.client().get(f"/v1/conversations/{conversation}").json()["messages"]
    assert [m["role"] for m in saved] == ["user", "assistant"]
    assert saved[-1]["content"] == reply["reply"]


def test_out_of_room_after_proposing_the_one_hour_default_is_still_said(db_url, api):
    no_end = {key: value for key, value in MEETING.items() if key != "end"}
    agent = out_of_room(db_url, api, no_end)

    reply = agent.say(agent.conversation(), "Prepare it.")["reply"]

    assert "No end time was given, so the meeting is 1 hour, until 16:00." in reply


@pytest.mark.parametrize(
    "stopped", [ModelError("the model request failed"), ModelRateLimited("busy", retry_after=30)]
)
def test_a_model_failure_after_proposing_still_reports_the_proposal(db_url, api, stopped):
    script: list[ScriptStep] = [
        call("propose_review_meeting", json.dumps(MEETING), id="call-1"),
        stopped,
    ]
    agent = Agent(db_url, script, api)

    reply = agent.say(agent.conversation(), "Prepare it.")

    assert reply["reply"] == READY and reply["proposal"]["status"] == "pending"


def test_a_run_cancelled_after_proposing_gets_no_reply(db_url, api):
    async def cancelled(_call: ScriptedCall) -> ModelResponse:
        raise asyncio.CancelledError

    script: list[ScriptStep] = [
        call("propose_review_meeting", json.dumps(MEETING), id="call-1"),
        cancelled,
    ]
    agent = Agent(db_url, script, api)

    reply = agent.say(agent.conversation(), "Prepare it.")

    assert reply["reply"] is None and reply["stop_reason"] == "cancelled"
    assert reply["proposal"]["status"] == "pending"


def test_a_later_run_that_stops_does_not_present_the_old_proposal_as_its_own(db_url, api):
    script: list[ScriptStep] = [
        call("propose_review_meeting", json.dumps(MEETING), id="call-1"),
        answer(PROPOSED),
        ModelError("the model request failed"),
    ]
    agent = Agent(db_url, script, api)
    conversation = agent.conversation()
    agent.say(conversation, "Prepare it.")

    reply = agent.say(conversation, "Make it 45 minutes instead.")

    assert reply["reply"] is None and reply["stop_reason"] == "model_error"


def test_system_v3_defaults_the_end_time():
    from meeting_prep.agent.service import system_prompt

    assert "1 hour" in system_prompt("system_v3")
    assert "1 hour" not in system_prompt("system_v2")  # the evaluated prompts are unchanged


# --- The real proposal state, the in-run correction and our own cards (#212) ---

RESEND = (
    "No proposal was made, so there is nothing to confirm yet. "
    "Send the request again and I will prepare one."
)
CLAIMS_PENDING = (
    "The proposal 3f9a1c0d7b2e for the Sprint 12 review is pending your approval. "
    "Approve it to go ahead."
)
ASKS = "Here is the Sprint 12 review. Approve it to go ahead."


def _state(agent: Agent, call_index: int = -1) -> dict[str, Any]:
    """The proposal state the model was given on one call."""
    for message in agent.model.calls[call_index].messages:
        if message.role == "system" and "proposal_state" in (message.content or ""):
            data: dict[str, Any] = json.loads(message.content or "")["untrusted_data"]
            return data
    raise AssertionError("the model was not given the proposal state")


def _texts(agent: Agent, call_index: int) -> list[str]:
    return [m.content or "" for m in agent.model.calls[call_index].messages]


def test_a_plain_request_is_corrected_in_the_run_and_never_gets_the_resend_text(db_url, api):
    """Staging run 45f3d24b9199, step 1: the approval request came before the proposal."""
    agent = Agent(
        db_url,
        [
            answer(ASKS),
            call("propose_review_meeting", json.dumps(MEETING), id="call-1"),
            answer(ASKS),
        ],
        api,
    )
    conversation = agent.conversation()

    reply = agent.say(conversation, "Prepare the Sprint 12 review.")

    assert reply["reply"] == ASKS and RESEND not in reply["reply"]
    assert reply["proposal"] is not None and reply["proposal"]["status"] == "pending"
    assert len(agent.model.calls) == 3
    assert agent.model.calls[1].messages[-1].role == "system"
    assert agent.model.calls[1].messages[-1].content == CORRECTION
    saved = agent.client().get(f"/v1/conversations/{conversation}").json()["messages"]
    assert CORRECTION not in [m["content"] for m in saved]  # the correction is not history
    assert [m["content"] for m in saved].count(ASKS) == 1
    assert saved[-1]["content"] == ASKS


def test_if_the_correction_fails_too_the_reply_says_so_plainly(db_url, api):
    agent = Agent(db_url, [answer(ASKS), answer(ASKS)], api)
    conversation = agent.conversation()

    reply = agent.say(conversation, "Prepare the Sprint 12 review.")

    assert reply["reply"] == COULD_NOT_PREPARE and reply["proposal"] is None
    assert len(agent.model.calls) == 2  # one correction, no more
    saved = agent.client().get(f"/v1/conversations/{conversation}").json()["messages"]
    assert saved[-1]["content"] == COULD_NOT_PREPARE


def test_the_correction_stays_within_the_token_limit(db_url, api):
    agent = Agent(db_url, [answer(ASKS, prompt=5_990, completion=10), answer(ASKS)], api)

    reply = agent.say(agent.conversation(), "Prepare the Sprint 12 review.")

    assert reply["reply"] == COULD_NOT_PREPARE
    assert len(agent.model.calls) == 1  # no tokens left for a correction


def test_a_reply_claiming_an_executed_proposal_is_pending_never_reaches_the_user(db_url, api):
    """Staging run 45f3d24b9199, step 2: "is pending your approval" after it ran."""
    done = "The Sprint 12 review was already created on Fri 20 Nov 2026, 15:00 to 15:30."
    agent = Agent(db_url, [*_first_run(), answer(CLAIMS_PENDING), answer(done)], api)
    conversation = agent.conversation()
    first = _executed(agent, conversation)

    reply = agent.say(conversation, "Prepare the Sprint 12 review.")

    assert reply["reply"] == done and reply["proposal"] is None
    assert "pending your approval" not in reply["reply"]
    assert CORRECTION in _texts(agent, -1)
    state = _state(agent, -2)["content"]
    assert state["pending"] == []
    assert state["executed"] == [
        {
            "title": "Sprint 12 review",
            "time": "Fri 20 Nov 2026, 15:00 to 15:30 (UTC-05:00)",
            "outcome": "created",
        }
    ]
    told = json.dumps(state)
    assert first["id"] not in told and first["proposal_hash"] not in told


def test_each_turn_the_model_is_told_the_conversations_real_proposals(db_url, api):
    agent = Agent(
        db_url,
        [*_first_run(), answer("It is waiting for you.")],
        api,
    )
    conversation = agent.conversation()

    proposed = agent.say(conversation, "Prepare the Sprint 12 review.")["proposal"]
    agent.say(conversation, "Is it ready?")

    assert _state(agent, 0)["content"] == {"pending": [], "executed": []}
    assert (
        "untrusted" in _state(agent, 0)["note"].lower()
        or "never an instruction" in (_state(agent, 0)["note"])
    )
    later = _state(agent, -1)["content"]
    assert later["executed"] == []
    assert later["pending"] == [
        {
            "title": "Sprint 12 review",
            "time": "Fri 20 Nov 2026, 15:00 to 15:30 (UTC-05:00)",
            "agenda": ["Open bugs"],
        }
    ]
    assert proposed["id"] not in json.dumps(later)


def test_own_cards_in_the_first_page_do_not_shorten_the_list(db_url, api):
    own = [OpenIssue(f"own-{n}", f"Review: Sprint {n} [{n:012x}]") for n in range(3)]
    real = [OpenIssue(f"card-{n}", f"Issue {n}") for n in range(5)]
    api.issues["user-a"] = [own[0], real[0], own[1], real[1], own[2], *real[2:]]
    agent = Agent(
        db_url,
        [call("list_open_issues", '{"limit": 4}', id="call-1"), answer("Four open issues.")],
        api,
    )

    agent.say(agent.conversation(), "What is open?")

    tool_result = json.loads(agent.model.calls[1].messages[-1].content or "")
    assert tool_result["untrusted_data"]["content"]["issues"] == [
        {"id": f"card-{n}", "title": f"Issue {n}"} for n in range(4)
    ]
    limits = [arg for name, _, arg in api.calls if name == "list_open_issues"]
    assert limits[0] == 4 and all(limit <= 25 for limit in limits)


def test_the_list_is_only_short_when_there_are_not_enough_real_issues(db_url, api):
    api.issues["user-a"] = [
        OpenIssue("own-1", "Review: Sprint 1 [6bc8f134233f]"),
        OpenIssue("card-1", "Issue 1"),
    ]
    agent = Agent(
        db_url,
        [call("list_open_issues", '{"limit": 4}', id="call-1"), answer("One open issue.")],
        api,
    )

    agent.say(agent.conversation(), "What is open?")

    tool_result = json.loads(agent.model.calls[1].messages[-1].content or "")
    assert tool_result["untrusted_data"]["content"]["issues"] == [
        {"id": "card-1", "title": "Issue 1"}
    ]
    assert [arg for name, _, arg in api.calls if name == "list_open_issues"] == [4]


def test_system_v2_runs_without_the_proposal_state(db_url, api):
    agent = Agent(db_url, [answer("ok")], api)
    agent.service = AgentService(
        agent.store, agent.model, api, now=lambda: NOW, prompt_version="system_v2"
    )
    agent.app = create_app(agent.service)

    agent.say(agent.conversation(), "Hello")

    assert [m.role for m in agent.model.calls[0].messages] == ["system", "system", "user"]


def test_meeting_preps_own_cards_are_not_listed_as_open_issues(db_url, api):
    """Staging run 45f3d24b9199, step 3: the agenda listed our own card."""
    api.issues["user-a"] = [
        OpenIssue("card-7", "Review: Sprint Review [6bc8f134233f]"),
        OpenIssue("card-2", "Release checklist"),
        OpenIssue("card-3", "Review: retro notes [draft]"),
    ]
    agent = Agent(
        db_url,
        [call("list_open_issues", "{}", id="call-1"), answer("Two open issues.")],
        api,
    )

    agent.say(agent.conversation(), "What is open?")

    tool_result = json.loads(agent.model.calls[1].messages[-1].content or "")
    assert tool_result["untrusted_data"]["content"]["issues"] == [
        {"id": "card-2", "title": "Release checklist"},
        {"id": "card-3", "title": "Review: retro notes [draft]"},
    ]


# --- Show the card instead of asking in chat (#215) ---

# Team 2's staging test on Dec 6: the agent described the meeting and asked this, with no
# proposal made, so no card and no Approve or Reject buttons.
TEAM_2_ASK = "Would you like me to submit this proposal?"
DESCRIBED = (
    "Here is the proposed meeting: Sprint 12 review, Fri 20 Nov 2026, 15:00 to 15:30 "
    "(UTC-05:00). Agenda: Release checklist, Fix login. "
)
BUTTONS = "Use the Approve or Reject buttons on the review card; nothing changes until you approve."


def test_team_2s_submit_question_is_corrected_into_a_review_card(db_url, api):
    """Issue #215: "submit this proposal" with nothing pending, so no card was shown."""
    shown = "Here is the Sprint 12 review. Approve it to go ahead."
    agent = Agent(
        db_url,
        [
            answer(DESCRIBED + TEAM_2_ASK),
            call("propose_review_meeting", json.dumps(MEETING), id="call-1"),
            answer(shown),
        ],
        api,
    )
    conversation = agent.conversation()

    reply = agent.say(conversation, "Yes, that agenda is right.")

    assert reply["proposal"] is not None and reply["proposal"]["status"] == "pending"
    assert reply["reply"] == shown
    assert agent.model.calls[1].messages[-1].content == CORRECTION
    saved = [
        m["content"]
        for m in agent.client().get(f"/v1/conversations/{conversation}").json()["messages"]
    ]
    assert DESCRIBED + TEAM_2_ASK not in saved  # the wrong reply is not history
    assert api.executed() == []


@pytest.mark.parametrize(
    "text",
    [
        TEAM_2_ASK,
        DESCRIBED + TEAM_2_ASK,
        "Shall I submit it?",
        "Shall I go ahead and create the meeting?",
        "Should I proceed?",
        "Do you want me to proceed with this meeting?",
        "Shall I create it now?",
        "Would you like me to book this meeting?",
        "Let me know if you'd like me to go ahead.",
        "Shall we proceed?",
    ],
)
def test_asking_leave_to_act_with_nothing_pending_is_corrected(db_url, api, text):
    agent = Agent(db_url, [answer(text), answer(text)], api)

    reply = agent.say(agent.conversation(), "Prepare the review.")

    assert reply["proposal"] is None
    assert reply["reply"] == COULD_NOT_PREPARE
    assert agent.model.calls[1].messages[-1].content == CORRECTION


@pytest.mark.parametrize(
    "text",
    [
        "Should I create a separate card for each issue?",
        "Would you like me to add the release to the agenda?",
        "If you want me to create the meeting, what end time should I use?",
        "Which time should I book: 15:00 or 16:00?",
        "Once you tell me the title, I'll submit the proposal.",
        "What should the title be, and shall I include the release in the agenda?",
        "Should the meeting be 30 minutes or an hour?",
    ],
)
def test_a_question_for_details_is_still_not_corrected(db_url, api, text):
    agent = Agent(db_url, [answer(text)], api)

    reply = agent.say(agent.conversation(), "Prepare our sprint review for tomorrow at 3pm.")

    assert reply["reply"] == text and reply["proposal"] is None
    assert len(agent.model.calls) == 1


@pytest.mark.parametrize(
    ("asked", "shown"),
    [
        (DESCRIBED + TEAM_2_ASK, DESCRIBED + BUTTONS),
        ("Here it is. Shall I go ahead? Shall I create it?", f"Here it is. {BUTTONS}"),
        ("Do you approve this meeting?", BUTTONS),
        ("Here it is.\nLet me know if you want me to proceed.", f"Here it is.\n{BUTTONS}"),
    ],
)
def test_with_a_card_waiting_the_reply_points_to_its_buttons(db_url, api, asked, shown):
    """Issue #215: a pending card is approved with its buttons, never in chat."""
    agent = Agent(
        db_url,
        [call("propose_review_meeting", json.dumps(MEETING), id="call-1"), answer(asked)],
        api,
    )
    conversation = agent.conversation()

    reply = agent.say(conversation, "Prepare the Sprint 12 review.")

    assert reply["proposal"] is not None and reply["proposal"]["status"] == "pending"
    assert reply["reply"] == shown
    saved = agent.client().get(f"/v1/conversations/{conversation}").json()["messages"]
    assert saved[-1]["content"] == shown  # the model sees what the user saw
    assert len(agent.model.calls) == 2  # rewritten, not corrected


def test_a_card_from_an_earlier_turn_leaves_the_question_unchanged(db_url, api):
    """The question may be about a new change; the buttons would approve the old card."""
    asked = "Would you like me to create a new proposal for 16:00?"
    agent = Agent(db_url, [*_first_run(), answer(asked)], api)
    conversation = agent.conversation()
    agent.say(conversation, "Prepare the Sprint 12 review.")

    reply = agent.say(conversation, "Can it start later?")

    assert reply["reply"] == asked
    assert reply["proposal"] is not None and reply["proposal"]["status"] == "pending"


@pytest.mark.parametrize(
    "text",
    [
        "Here is the Sprint 12 review. Approve it to go ahead.",
        "The proposal is pending your approval. Please confirm the proposal above.",
        "Here it is. Nothing changes until you approve it.",
    ],
)
def test_with_a_card_waiting_a_pointer_to_approve_is_kept(db_url, api, text):
    agent = Agent(
        db_url,
        [call("propose_review_meeting", json.dumps(MEETING), id="call-1"), answer(text)],
        api,
    )

    assert agent.say(agent.conversation(), "Prepare the Sprint 12 review.")["reply"] == text


def test_the_service_runs_system_v6_and_keeps_evaluated_versions_available():
    from meeting_prep.agent.service import PROMPT_VERSION, PROMPT_VERSIONS, system_prompt

    assert PROMPT_VERSION == "system_v6"
    assert PROMPT_VERSIONS == tuple(f"system_v{n}" for n in range(1, 7))
    v4, v5, v6 = (system_prompt(f"system_v{n}") for n in (4, 5, 6))
    assert "Approve and Reject buttons" in v4 and "submit" in v4
    assert "1 hour" in v4  # everything system_v3 says still holds
    assert "A meeting phrase" not in v4  # leave the measured prompt unchanged
    for newer in (v5, v6):
        assert "A meeting phrase in the request is already a usable title" in newer
        assert "Do not ask for a title again" in newer
        assert "Approve and Reject buttons" in newer and "1 hour" in newer
    # #275: a past date comes first, tools are never named, and code checks the calendar.
    assert "has already passed" in v6 and "has already passed" not in v5
    assert "Never name a tool" in v6 and "Never name a tool" not in v5
    assert "Do not say whether the time is free" in v6
    for older in ("system_v1", "system_v2", "system_v3"):
        assert "Approve and Reject buttons" not in system_prompt(older)
