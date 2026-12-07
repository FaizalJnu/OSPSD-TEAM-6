"""Results a person can read: local times, named links, the account and board (#219)."""

import pytest
from fastapi.testclient import TestClient

from meeting_interface.agenda_view import Agenda, parse_agenda
from meeting_interface.agent_models import Outcome, OutcomeStatus, Proposal
from meeting_interface.chat import calendar_day_url, in_offset, local_meeting_time, proposal_offset
from meeting_interface.connections_client import Connection, ConnectionsError
from meeting_interface.fake_agent import REVIEW, proposal
from meeting_interface.fake_connections import FakeConnectionsClient
from meeting_interface.fake_documents import FakeDocumentsClient
from meeting_interface.messages import RUN_REFERENCE

CARD = "6b10b98b86c2342909a33180"
# 20:00 in New York on December 8 is already December 9 in UTC.
EVENING = {
    "status": "completed",
    "run_id": "8a8047028425",
    "issue": {"id": CARD},
    "event": {"id": "evt-1", "start": "2026-12-09T01:00:00Z", "end": "2026-12-09T01:30:00Z"},
    "agenda": {"path": "/reviews/2026-12-09-launch-review-8a8047028425.md"},
}
AGENDA = (
    "# Review: Launch review\n\n"
    "- When: 2026-12-09T01:00:00Z to 2026-12-09T01:30:00Z\n"
    "- Calendar event: evt-1\n"
    f"- Tracker issue: {CARD}\n"
    "- Run: 8a8047028425\n\n"
    "## Agenda\n\n"
    "1. Open bugs\n"
    "2. <b>Demo</b>\n"
)
PATH = "/reviews/2026-12-09-launch-review-8a8047028425.md"


def evening_proposal() -> Proposal:
    action = REVIEW.__class__(
        REVIEW.kind,
        REVIEW.operation,
        {
            **REVIEW.arguments,
            "start": "2026-12-08T20:00:00-05:00",
            "end": "2026-12-08T20:30:00-05:00",
        },
    )
    return proposal(
        status="executed",
        actions=[action],
        outcomes=[Outcome(0, REVIEW.kind, OutcomeStatus.SUCCEEDED, EVENING)],
    )


def connect_calendar(
    fake_connections: FakeConnectionsClient,
    account: str = "lead@example.com",
    status: str = "connected",
) -> None:
    fake_connections.connections["google_calendar"] = Connection("google_calendar", account, status)


# --- Times and links -----------------------------------------------------------------------


def test_the_offset_comes_from_the_proposed_start():
    assert proposal_offset(evening_proposal()) == "-05:00"
    assert proposal_offset(proposal(actions=[])) is None


def test_a_utc_time_moves_to_the_persons_offset():
    moved = in_offset("2026-12-09T01:00:00Z", "-05:00")

    assert moved is not None and moved.isoformat() == "2026-12-08T20:00:00-05:00"


@pytest.mark.parametrize("offset", [None, "", "abc", "+25:00", "-05:00; x"])
def test_an_unusable_offset_leaves_the_time_as_written(offset):
    moved = in_offset("2026-12-09T01:00:00Z", offset)

    assert moved is not None and moved.isoformat() == "2026-12-09T01:00:00+00:00"


def test_meeting_time_is_shown_in_the_persons_offset():
    shown = local_meeting_time("2026-12-09T01:00:00Z", "2026-12-09T01:30:00Z", "-05:00")

    assert shown == "Tue 08 Dec 2026, 20:00 to 20:30 (UTC-05:00)"


def test_the_calendar_day_is_the_persons_day_not_the_utc_day():
    url = calendar_day_url("2026-12-09T01:00:00Z", "-05:00")

    assert url == "https://calendar.google.com/calendar/r/day/2026/12/8"


def test_the_calendar_link_names_the_connected_account():
    url = calendar_day_url("2026-12-09T01:00:00Z", "-05:00", "lead+test@example.com")

    assert url == (
        "https://calendar.google.com/calendar/r/day/2026/12/8?authuser=lead%2Btest%40example.com"
    )


# --- After approving ------------------------------------------------------------------------


def approve(client: TestClient) -> str:
    return client.post("/proposals/p-1/approve", data={"proposal_hash": "hash-p-1"}).text


def test_done_links_the_persons_day_as_the_connected_account(client, fake_agent, fake_connections):
    connect_calendar(fake_connections)
    fake_agent.next_proposal = evening_proposal()

    page = approve(client)

    assert (
        'href="https://calendar.google.com/calendar/r/day/2026/12/8?authuser=lead%40example.com"'
        in page
    )
    assert "Opens as lead@example.com, the Google account you connected." in page
    assert f"/agenda?path={PATH}&amp;offset=-05%3A00" in page


def test_done_explains_the_run_id(client, fake_agent):
    fake_agent.next_proposal = evening_proposal()

    page = approve(client)

    assert "8a8047028425" in page
    assert RUN_REFERENCE in page


def test_without_a_calendar_connection_the_link_names_no_account(
    client, fake_agent, fake_connections
):
    connect_calendar(fake_connections, status="needs_attention")
    fake_agent.next_proposal = evening_proposal()

    page = approve(client)

    assert 'href="https://calendar.google.com/calendar/r/day/2026/12/8"' in page
    assert "authuser" not in page and "Opens as" not in page


def test_connections_that_cannot_be_read_still_show_the_result(
    client, fake_agent, fake_connections
):
    fake_connections.next_error = ConnectionsError("api_unreachable", "down")
    fake_agent.next_proposal = evening_proposal()

    page = approve(client)

    assert ">Done<" in page
    assert 'href="https://calendar.google.com/calendar/r/day/2026/12/8"' in page


def test_rejecting_does_not_read_connections(client, fake_agent, fake_connections):
    client.post("/proposals/p-1/reject")

    assert not any(op == "summaries" for op, _, _ in fake_connections.calls)


# --- The agenda page ------------------------------------------------------------------------


def test_the_saved_agenda_is_read_into_its_parts():
    assert parse_agenda(AGENDA) == Agenda(
        title="Launch review",
        start="2026-12-09T01:00:00Z",
        end="2026-12-09T01:30:00Z",
        event_id="evt-1",
        issue_id=CARD,
        run_id="8a8047028425",
        items=["Open bugs", "<b>Demo</b>"],
    )


def test_an_agenda_without_items_has_none():
    empty = AGENDA.split("## Agenda")[0] + "## Agenda\n\nNo agenda items.\n"

    parsed = parse_agenda(empty)

    assert parsed is not None and parsed.items == []


@pytest.mark.parametrize(
    "content",
    [
        "",
        "# Sprint review\n\n1. Open bugs",
        AGENDA.replace("## Agenda", "## Notes"),
        AGENDA.replace("- Run: 8a8047028425\n", ""),
        AGENDA.replace("- Run:", "- Owner:"),
        AGENDA.replace(" to 2026-12-09T01:30:00Z", ""),
        AGENDA + "Some closing words\n",
    ],
)
def test_any_other_shape_is_not_read_into_parts(content):
    assert parse_agenda(content) is None


def show_agenda(client: TestClient, fake_documents: FakeDocumentsClient, **params: str) -> str:
    fake_documents.files[PATH] = AGENDA
    return client.get("/agenda", params={"path": PATH, **params}).text


def test_the_agenda_page_shows_local_times_and_named_links(
    client, fake_documents, fake_connections
):
    connect_calendar(fake_connections)

    page = show_agenda(client, fake_documents, offset="-05:00")

    assert "<h2>Launch review</h2>" in page
    assert "Tue 08 Dec 2026, 20:00 to 20:30 (UTC-05:00)" in page
    assert f'href="https://trello.com/c/{CARD}"' in page
    assert (
        'href="https://calendar.google.com/calendar/r/day/2026/12/8?authuser=lead%40example.com"'
        in page
    )
    assert RUN_REFERENCE in page
    assert "<li>Open bugs</li>" in page
    assert "Times are in UTC" not in page


def test_agenda_text_is_escaped(client, fake_documents):
    page = show_agenda(client, fake_documents, offset="-05:00")

    assert "<b>Demo</b>" not in page
    assert "&lt;b&gt;Demo&lt;/b&gt;" in page


def test_the_saved_document_is_still_there_to_read(client, fake_documents):
    page = show_agenda(client, fake_documents, offset="-05:00")

    assert "Show the saved document" in page
    assert f"Tracker issue: {CARD}" in page


@pytest.mark.parametrize("params", [{}, {"offset": "nonsense"}])
def test_without_a_usable_offset_the_page_says_times_are_utc(client, fake_documents, params):
    page = show_agenda(client, fake_documents, **params)

    assert "Wed 09 Dec 2026, 01:00 to 01:30 (UTC+00:00)" in page
    assert "Times are in UTC." in page


# --- Where new cards go --------------------------------------------------------------------


def test_connections_page_names_the_board_with_the_list(client, fake_connections):
    fake_connections.connections["trello"] = Connection(
        "trello",
        "lead",
        "connected",
        {"board_id": "b" * 24, "list_id": "l" * 24, "list_name": "To do", "board_name": "Team 6"},
    )

    page = client.get("/connections").text

    assert "the list <strong>To do</strong> on the board <strong>Team 6</strong>." in page


def test_a_list_chosen_before_board_names_were_kept_shows_the_list_alone(client, fake_connections):
    fake_connections.connections["trello"] = Connection(
        "trello",
        "lead",
        "connected",
        {"board_id": "b" * 24, "list_id": "l" * 24, "list_name": "To do"},
    )

    page = client.get("/connections").text

    assert "the list <strong>To do</strong>." in page
    assert "on the board" not in page
