"""Weekdays next to dates are computed in code, never trusted from the model (#228)."""

import json

import pytest

from meeting_prep.agent.weekdays import correct_weekdays, local_time
from meeting_prep.db import upgrade
from tests.fake_api import FakeApi
from tests.test_agent_app import MEETING, Agent, answer, call

# --- correct_weekdays ---


def test_the_staging_reply_gets_the_right_weekday():
    # 2026-12-12 is a Saturday; on staging the agent said Monday.
    reply = "Start: 2026-12-12 15:00 -05:00 (Monday)"

    assert correct_weekdays(reply) == "Start: 2026-12-12 15:00 -05:00 (Saturday)"


@pytest.mark.parametrize(
    "text",
    [
        "Start: 2026-12-12 15:00 -05:00 (Saturday)",
        "Saturday 2026-12-12",
        "Sat 12 Dec 2026, 15:00 to 16:00 (UTC-05:00)",
        "Saturday, December 12, 2026",
        "2026-12-08 (Tues)",
    ],
)
def test_a_right_weekday_is_left_alone(text):
    assert correct_weekdays(text) == text


def test_every_date_in_a_reply_gets_its_own_weekday():
    reply = (
        "Options: Wednesday 2026-12-07 at 14:00, Monday, 2026-12-12 at 10:00, "
        "or 2026-12-14T09:00:00-05:00 (Friday)."
    )

    assert correct_weekdays(reply) == (
        "Options: Monday 2026-12-07 at 14:00, Saturday, 2026-12-12 at 10:00, "
        "or 2026-12-14T09:00:00-05:00 (Monday)."
    )


@pytest.mark.parametrize(
    ("text", "corrected"),
    [
        # ISO date alone, with a time, with Z, with an offset and a zone name.
        ("Friday 2026-12-12", "Saturday 2026-12-12"),
        ("2026-12-12T15:00:00Z (Fri)", "2026-12-12T15:00:00Z (Sat)"),
        (
            "2026-12-07 14:00 EST (UTC-05:00) (Friday)",
            "2026-12-07 14:00 EST (UTC-05:00) (Monday)",
        ),
        ("2026-12-12 at 3:00 pm (Monday)", "2026-12-12 at 3:00 pm (Saturday)"),
        ("2026-12-12, Monday.", "2026-12-12, Saturday."),
        # Month names, either order, short or long.
        ("Tuesday December 7, 2026, 14:00", "Monday December 7, 2026, 14:00"),
        ("Mon 12 Dec 2026", "Sat 12 Dec 2026"),
        ("Mon. 8th of December 2026", "Tue. 8th of December 2026"),
        # The case it was written in is kept.
        ("MONDAY 2026-12-12", "SATURDAY 2026-12-12"),
        ("monday 2026-12-12", "saturday 2026-12-12"),
        # Both sides of one date.
        ("Monday 2026-12-07 (Friday)", "Monday 2026-12-07 (Monday)"),
    ],
)
def test_a_wrong_weekday_next_to_a_date_is_corrected(text, corrected):
    assert correct_weekdays(text) == corrected


def test_how_the_model_writes_dates_with_non_breaking_hyphens_and_narrow_spaces():
    # From the evaluation (docs/EVALUATION.md, scenario_3 run 3).
    reply = (
        "**When:** Wednesday\u202f2026\u201112\u201107,\u202f14:00\u202f\u2013\u202f14:30"
        "\u202fAmerica/New_York (UTC\u201105:00)"
    )

    assert correct_weekdays(reply) == reply.replace("Wednesday", "Monday")


@pytest.mark.parametrize(
    "text",
    [
        "The review is on 2026-12-12 at 15:00 (UTC-05:00).",
        "Starts 12 Dec 2026.",
        "December 12, 2026 at 3 pm",
    ],
)
def test_a_date_with_no_weekday_is_left_alone(text):
    assert correct_weekdays(text) == text


@pytest.mark.parametrize(
    "text",
    [
        "Monday standup is moved; see issue 2026-12.",
        "Build 2026-13-45 (Monday) is not a date.",
        "Monday, December 12 works for me.",  # no year: not checked
        "I sat 12 Dec 2026 aside.",  # "sat" as a word is not a weekday
        "Version 12026-12-12 (Monday)",
        "Ticket #2026-12-12-1 (Monday)",
        "We meet Monday and Friday, 15:00 to 16:00.",
    ],
)
def test_text_that_is_not_a_weekday_next_to_a_date_is_not_touched(text):
    assert correct_weekdays(text) == text


def test_a_weekday_before_the_next_date_belongs_to_that_date():
    assert correct_weekdays("2026-12-07, Tuesday 2026-12-08") == "2026-12-07, Tuesday 2026-12-08"
    assert correct_weekdays("2026-12-07, Friday 2026-12-08") == "2026-12-07, Tuesday 2026-12-08"


# --- local_time ---


def test_local_time_gives_the_weekday_in_the_users_time_zone():
    # 01:00 UTC on Saturday is still Friday evening in New York.
    assert local_time("2026-12-12T01:00:00Z", "America/New_York") == (
        "Friday 2026-12-11 20:00 (UTC-05:00)"
    )
    assert local_time("2026-12-12T15:00:00-05:00") == "Saturday 2026-12-12 15:00 (UTC-05:00)"
    assert local_time("2026-12-12") is None  # no offset: not a point in time
    assert local_time("soon") is None


# --- Through the service ---


@pytest.fixture
def db_url(tmp_path) -> str:
    url = f"sqlite:///{tmp_path / 'agent.sqlite3'}"
    upgrade(url)
    return url


def test_the_user_sees_and_the_history_keeps_the_corrected_weekday(db_url):
    meeting = {**MEETING, "start": "2026-12-12T15:00:00-05:00", "end": "2026-12-12T16:00:00-05:00"}
    agent = Agent(
        db_url,
        [
            call("propose_review_meeting", json.dumps(meeting), id="call-1"),
            answer("Start: 2026-12-12 15:00 -05:00 (Monday). Approve it on the card."),
        ],
        FakeApi(),
    )
    conversation = agent.conversation()

    reply = agent.say(conversation, "Prepare the Sprint 12 review on Saturday at 3 pm.")

    assert reply["reply"].startswith("Start: 2026-12-12 15:00 -05:00 (Saturday).")
    assert "Monday" not in reply["reply"]
    saved = agent.client().get(f"/v1/conversations/{conversation}").json()["messages"]
    assert saved[-1]["content"] == reply["reply"]
    # The tool result gave the model the weekday, computed in code.
    proposed = json.loads(str(agent.model.calls[1].messages[-1].content))
    content = proposed["untrusted_data"]["content"]
    assert content["start_local"] == "Saturday 2026-12-12 15:00 (UTC-05:00)"
