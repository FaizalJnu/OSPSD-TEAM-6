"""Fixes from the signed-in staging check: resuming a chat, result links, the agenda."""

import pytest

from meeting_interface.agent_client import AgentError
from meeting_interface.agent_models import ChatLine, MessageReply, Outcome, OutcomeStatus
from meeting_interface.chat import asks_for_approval
from meeting_interface.documents_client import DocumentsError
from meeting_interface.fake_agent import REVIEW, proposal
from tests.conftest import ORIGIN, TOKEN

FIRST = {"conversation_id": "", "time_zone": "America/New_York", "text": "prep my Friday review"}
CHAT_COOKIE = "chat_conversation"
CARD = "6b10b98b86c2342909a33180"
RUN = {
    "status": "completed",
    "run_id": "f4429ea476c0",
    "replayed": False,
    "issue": {"id": CARD},
    "event": {
        "id": "frgvborbsuuqsens1fmo2couo4",
        "start": "2026-12-04T15:00:00-05:00",
        "end": "2026-12-04T15:30:00-05:00",
    },
    "agenda": {"path": "/meetings/2026-12-04-sprint-review-f4429ea476c0.md"},
}


# --- Returning to the chat --------------------------------------------------------------


def test_the_conversation_is_remembered_for_the_chat_pages(client):
    response = client.post("/chat/messages", data=FIRST)

    cookie = response.headers["set-cookie"]
    assert f"{CHAT_COOKIE}=c-1" in cookie
    assert "Path=/chat" in cookie
    assert "HttpOnly" in cookie


def test_coming_back_shows_the_messages_and_the_pending_proposal(client, fake_agent):
    client.post("/chat/messages", data=FIRST)
    client.get("/connections")

    page = client.get("/chat").text

    assert "prep my Friday review" in page
    assert "Approve it to go ahead." in page
    assert 'hx-post="/proposals/p-1/approve"' in page
    assert 'id="conversation-id" name="conversation_id" value="c-1"' in page


def test_a_conversation_that_cannot_be_read_starts_fresh(client, fake_agent):
    client.cookies.set(CHAT_COOKIE, "c-gone", path="/chat")

    response = client.get("/chat")

    assert 'name="conversation_id" value=""' in response.text
    assert f'{CHAT_COOKIE}=""' in response.headers["set-cookie"]


def test_signed_out_chat_reads_no_conversation(anon, fake_agent):
    anon.cookies.set(CHAT_COOKIE, "c-1", path="/chat")

    anon.get("/chat")

    assert fake_agent.tokens == []


def test_new_conversation_forgets_the_old_one(client):
    client.post("/chat/messages", data=FIRST)

    response = client.post("/chat/new", headers={"Origin": ORIGIN}, follow_redirects=False)

    assert response.status_code == 303
    assert f'{CHAT_COOKIE}=""' in response.headers["set-cookie"]


def test_chat_lines_are_escaped(client, fake_agent):
    fake_agent.start_conversation("UTC")
    fake_agent.history["c-1"] = [ChatLine("user", "<b>x</b>")]
    client.cookies.set(CHAT_COOKIE, "c-1", path="/chat")

    page = client.get("/chat").text

    assert "<b>x</b>" not in page
    assert "&lt;b&gt;x&lt;/b&gt;" in page


# --- A reply that asks for approval with nothing to approve -------------------------------


def test_asking_for_approval_without_a_proposal_says_what_to_do(client, fake_agent):
    fake_agent.next_reply = MessageReply(
        "Please approve the proposal above.", "completed", "r-1", None, None
    )

    page = client.post("/chat/messages", data=FIRST).text

    assert "Nothing is waiting for your approval" in page
    assert "/approve" not in page


def test_an_ordinary_reply_has_no_such_note(client, fake_agent):
    page = client.post("/chat/messages", data={**FIRST, "text": "hello"}).text

    assert "Nothing is waiting for your approval" not in page


# Team 2's staging test on Dec 6 (#215): the agent asked this with no card on screen.
TEAM_2_ASK = "Would you like me to submit this proposal?"


def test_asking_to_submit_without_a_proposal_says_what_to_do(client, fake_agent):
    fake_agent.next_reply = MessageReply(
        "Here is the proposed meeting: Sprint review, Fri 11 Dec 2026, 15:00 to 15:30. "
        + TEAM_2_ASK,
        "completed",
        "r-1",
        None,
        None,
    )

    page = client.post("/chat/messages", data=FIRST).text

    assert "Nothing is waiting for your approval" in page
    assert "/approve" not in page


@pytest.mark.parametrize(
    "text",
    [
        TEAM_2_ASK,
        "Please approve the proposal above.",
        "Do you approve this meeting?",
        "The proposal is pending your approval.",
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
def test_a_reply_asking_for_approval_or_leave_to_act_is_recognised(text):
    assert asks_for_approval(text)


@pytest.mark.parametrize(
    "text",
    [
        None,
        "hello",
        # The agent's questions for details (#210): nothing was asked to approve.
        "Could you confirm: 1. End time 2. Title? Once I have those details I'll prepare the "
        "proposal.",
        "Please confirm the start time.",
        "What end time should I use? Once I have it, I'll prepare the proposal for your approval.",
        "Should the agenda include the release? After you confirm, I will propose the meeting.",
        "Which title should I use? Once you confirm, I'll prepare the proposal for you.",
        "Should I create a separate card for each issue?",
        "Would you like me to add the release to the agenda?",
        "If you want me to create the meeting, what end time should I use?",
        "Which time should I book: 15:00 or 16:00?",
        "Once you tell me the title, I'll submit the proposal.",
        "Should the meeting be 30 minutes or an hour?",
    ],
)
def test_a_question_for_details_is_not_taken_for_an_approval_request(text):
    assert not asks_for_approval(text)


# --- What a finished request shows ---------------------------------------------------------


def executed(detail: dict[str, object]):
    return proposal(
        status="executed", outcomes=[Outcome(0, REVIEW.kind, OutcomeStatus.SUCCEEDED, detail)]
    )


def test_done_shows_the_card_event_and_agenda_with_links(client, fake_agent):
    fake_agent.next_proposal = executed(RUN)

    page = client.post("/proposals/p-1/approve", data={"proposal_hash": "hash-p-1"}).text

    assert f'href="https://trello.com/c/{CARD}"' in page
    assert 'href="https://calendar.google.com/calendar/r/day/2026/12/4"' in page
    assert (
        'href="/agenda?path=/meetings/2026-12-04-sprint-review-f4429ea476c0.md&amp;offset=-05%3A00"'
        in page
    )
    assert "f4429ea476c0" in page


def test_an_unexpected_card_id_is_shown_without_a_link(client, fake_agent):
    fake_agent.next_proposal = executed({**RUN, "issue": {"id": "javascript:alert(1)"}})

    page = client.post("/proposals/p-1/approve", data={"proposal_hash": "hash-p-1"}).text

    assert "trello.com/c/" not in page
    assert "javascript:alert(1)" in page


def test_an_outcome_without_a_run_still_renders(client, fake_agent):
    fake_agent.next_proposal = executed({"run_id": "3f9a1c0d7b2e"})

    page = client.post("/proposals/p-1/approve", data={"proposal_hash": "hash-p-1"}).text

    assert ">Done<" in page
    assert "3f9a1c0d7b2e" in page
    assert "/agenda" not in page


# --- Reading the agenda -------------------------------------------------------------------


def test_the_agenda_is_read_with_the_session(client, fake_documents):
    fake_documents.files["/meetings/a.md"] = "# Sprint review\n\n1. <b>Open bugs</b>"

    page = client.get("/agenda", params={"path": "/meetings/a.md"}).text

    assert fake_documents.calls == [(TOKEN, "/meetings/a.md")]
    # Not in the API's shape: shown formatted as it is (#219), never as raw Markdown.
    assert "<strong>Sprint review</strong>" in page
    assert "# Sprint review" not in page
    assert "&lt;b&gt;Open bugs&lt;/b&gt;" in page
    assert TOKEN not in page


def test_signed_out_agenda_asks_to_sign_in(anon, fake_documents):
    response = anon.get("/agenda", params={"path": "/meetings/a.md"})

    assert response.status_code == 401
    assert fake_documents.calls == []


def test_an_agenda_that_cannot_be_read_says_why(client, fake_documents):
    fake_documents.next_error = DocumentsError("not_found", "x")

    page = client.get("/agenda", params={"path": "/meetings/a.md"}).text

    assert "could not be read" in page


def test_unknown_agent_error_on_resume_is_not_shown(client, fake_agent):
    fake_agent.next_error = AgentError("api_unreachable", "x")
    client.cookies.set(CHAT_COOKIE, "c-1", path="/chat")

    assert client.get("/chat").status_code == 200


# --- The HTTP clients ---------------------------------------------------------------------


def test_documents_client_reads_with_the_bearer_session():
    import httpx2 as httpx

    from meeting_interface.documents_client import HttpDocumentsClient

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"path": "/m/a.md", "content": "hello"})

    http = httpx.Client(base_url="https://api.test", transport=httpx.MockTransport(handler))

    assert HttpDocumentsClient(http).read(TOKEN, "/m/a.md") == "hello"
    assert seen[0].url.path == "/v1/documents"
    assert seen[0].url.params["path"] == "/m/a.md"
    assert seen[0].headers["authorization"] == f"Bearer {TOKEN}"


def test_agent_client_reads_a_conversation():
    import httpx2 as httpx

    from meeting_interface.agent_client import HttpAgentClient

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/conversations/c-1"
        return httpx.Response(
            200,
            json={
                "id": "c-1",
                "time_zone": "UTC",
                "messages": [{"role": "user", "content": "hi"}],
                "pending_proposal": None,
            },
        )

    http = httpx.Client(base_url="https://agent.test", transport=httpx.MockTransport(handler))

    conversation = HttpAgentClient(http, TOKEN).get_conversation("c-1")

    assert conversation.messages == [ChatLine("user", "hi")]
