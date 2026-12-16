"""A person asks the agent in plain words and sees its reply and any proposal."""

import pytest
from markupsafe import escape

from meeting_interface.agent_client import AgentError
from meeting_interface.agent_models import MessageReply, Proposal
from meeting_interface.fake_agent import FakeAgentClient, proposal
from meeting_interface.messages import STOP_REASONS
from tests.test_reply_text import STAGING_REPLY

FIRST = {"conversation_id": "", "time_zone": "America/New_York", "text": "prep my Friday review"}


def test_chat_page_has_the_message_form(client):
    page = client.get("/chat").text

    assert 'hx-post="/chat/messages"' in page
    assert 'name="text"' in page
    assert 'id="conversation-id"' in page
    assert '<option value="America/New_York" selected>' in page


def test_first_message_starts_a_conversation_in_the_chosen_zone(client, fake_agent):
    page = client.post("/chat/messages", data=FIRST).text

    assert fake_agent.started == ["America/New_York"]
    assert fake_agent.sent == [("c-1", "prep my Friday review")]
    assert 'id="conversation-id"' in page
    assert 'value="c-1"' in page
    assert 'hx-swap-oob="true"' in page


def test_later_messages_reuse_the_conversation(client, fake_agent):
    client.post("/chat/messages", data={**FIRST, "conversation_id": "c-9", "text": "hello"})

    assert fake_agent.started == []
    assert fake_agent.sent == [("c-9", "hello")]


def test_both_sides_of_the_exchange_are_shown(client):
    page = client.post("/chat/messages", data=FIRST).text

    assert "prep my Friday review" in page
    assert "Approve it to go ahead." in page


def test_proposal_card_shows_the_exact_changes(client):
    page = client.post("/chat/messages", data=FIRST).text

    assert "Sprint review" in page
    assert "Open bugs" in page
    assert "Release go or no-go" in page
    assert "Fri 27 Nov 2026" in page
    assert "15:00" in page and "15:30" in page
    assert "POST /v1/review-meetings" not in page
    assert "tracker issue, a calendar event, and the agenda document" in page
    assert 'name="proposal_hash" value="hash-p-1"' in page
    assert 'hx-post="/proposals/p-1/approve"' in page
    assert 'hx-post="/proposals/p-1/reject"' in page


def test_reply_without_a_proposal_has_no_approve_button(client, fake_agent):
    page = client.post("/chat/messages", data={**FIRST, "text": "hello"}).text

    assert "Approve" not in page


def test_a_run_that_stopped_early_says_why(client, fake_agent):
    fake_agent.next_reply = MessageReply(None, "token_limit", "r-1", None, None)

    page = client.post("/chat/messages", data=FIRST).text

    assert str(escape(STOP_REASONS["token_limit"])) in page


def test_a_proposal_whose_run_stopped_early_shows_the_reply_and_no_error(client, fake_agent):
    fake_agent.next_reply = MessageReply(
        "The proposal is ready.", "token_limit", "r-1", proposal("p-1"), None
    )

    page = client.post("/chat/messages", data=FIRST).text

    assert "The proposal is ready." in page and 'hx-post="/proposals/p-1/approve"' in page
    assert "stopped without an answer" not in page


def test_busy_agent_says_how_long_to_wait(client, fake_agent):
    fake_agent.next_error = AgentError("busy", "busy", retry_after=42)

    page = client.post("/chat/messages", data=FIRST).text

    assert "about 42 seconds" in page


def test_empty_message_is_not_sent(client, fake_agent):
    page = client.post("/chat/messages", data={**FIRST, "text": "   "}).text

    assert fake_agent.sent == []
    assert "Type a message" in page


def test_superseded_note_names_the_old_proposal(client, fake_agent):
    fake_agent.next_reply = MessageReply(
        "Changed the time.", "completed", "r-2", proposal("p-2", supersedes="p-1"), None
    )

    page = client.post("/chat/messages", data=FIRST).text

    assert "replaces the earlier proposal" in page


# Launch feedback #217: which proposal is current, readable replies, and the message box.


def say(fake_agent: FakeAgentClient, text: str, proposal_: Proposal | None = None) -> None:
    fake_agent.next_reply = MessageReply(text, "completed", "r-1", proposal_, None)


def test_agent_reply_formatting_is_rendered(client, fake_agent):
    say(fake_agent, "**Title:** Sprint 14\n- Open bugs\n- Demo")

    page = client.post("/chat/messages", data=FIRST).text

    assert "<strong>Title:</strong> Sprint 14" in page
    assert "<li>Open bugs</li><li>Demo</li>" in page
    assert "**Title:**" not in page


def test_agent_reply_cannot_add_markup(client, fake_agent):
    say(fake_agent, "<script>alert(1)</script>")

    page = client.post("/chat/messages", data=FIRST).text

    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_the_persons_own_message_is_shown_as_typed(client, fake_agent):
    say(fake_agent, "Noted.")

    page = client.post("/chat/messages", data={**FIRST, "text": "call it **Sprint 14**"}).text

    assert "call it **Sprint 14**" in page


def test_saved_replies_are_rendered_when_the_chat_is_reopened(client, fake_agent):
    say(fake_agent, "**Title:** Sprint 14")
    client.post("/chat/messages", data=FIRST)

    page = client.get("/chat").text

    assert "<strong>Title:</strong> Sprint 14" in page
    assert "prep my Friday review" in page


def test_a_sent_message_tells_the_page_to_clear_the_box(client):
    response = client.post("/chat/messages", data=FIRST)

    assert response.headers["HX-Trigger"] == "chat-message-sent"


@pytest.mark.parametrize("error", ["busy", "empty"])
def test_a_message_that_was_not_sent_stays_in_the_box(client, fake_agent, error):
    if error == "busy":
        fake_agent.next_error = AgentError("busy", "busy", retry_after=5)
    data = {**FIRST, "text": "   "} if error == "empty" else FIRST

    response = client.post("/chat/messages", data=data)

    assert "HX-Trigger" not in response.headers


def test_chat_page_loads_the_script_that_clears_the_box(client):
    page = client.get("/chat").text

    assert "/static/chat.js?v=" in page
    assert client.get("/static/chat.js").status_code == 200


def test_a_new_conversation_can_be_started_at_any_time(client):
    """#275: after the first message the button was missing until the page was reloaded."""
    page = client.get("/chat").text

    assert 'action="/chat/new"' in page and ">New conversation</button>" in page


@pytest.mark.parametrize("path", ["/", "/chat"])
def test_enter_sends_from_both_message_boxes(client, path):
    page = client.get(path).text

    assert "/static/enter_sends.js?v=" in page
    assert page.count("data-enter-sends") == 1
    assert client.get("/static/enter_sends.js").status_code == 200


def test_the_open_proposal_is_labelled_current(client):
    page = client.post("/chat/messages", data=FIRST).text

    assert "Current proposal" in page


def test_a_revision_redraws_the_replaced_card_without_its_buttons(client, fake_agent):
    client.post("/chat/messages", data=FIRST)

    page = client.post(
        "/chat/messages", data={**FIRST, "conversation_id": "c-1", "text": "prep it at 4 pm"}
    ).text

    replaced = page[page.index('id="proposal-p-1"') :]
    replaced = replaced[: replaced.index("</article>")]
    assert 'data-status="superseded"' in replaced
    assert 'hx-swap-oob="true"' in replaced
    assert "Replaced by a newer proposal" in replaced
    assert "Approve the current proposal instead." in replaced
    assert "/approve" not in replaced and "/reject" not in replaced
    assert 'hx-post="/proposals/p-2/approve"' in page
    assert "This replaces the earlier proposal." in page


def test_the_new_card_is_drawn_once_and_not_out_of_band(client, fake_agent):
    client.post("/chat/messages", data=FIRST)

    page = client.post(
        "/chat/messages", data={**FIRST, "conversation_id": "c-1", "text": "prep it at 4 pm"}
    ).text

    assert page.count('id="proposal-p-2"') == 1
    new = page[page.index('id="proposal-p-2"') :]
    new = new[: new.index(">")]
    assert "hx-swap-oob" not in new


def test_a_replaced_card_that_cannot_be_read_is_left_as_it_was(client, fake_agent, monkeypatch):
    def unreadable(proposal_id):
        raise AgentError("unavailable", "down")

    monkeypatch.setattr(fake_agent, "get_proposal", unreadable)
    say(fake_agent, "Moved it.", proposal("p-2", supersedes="p-1"))

    page = client.post("/chat/messages", data=FIRST).text

    assert 'id="proposal-p-1"' not in page
    assert "Moved it." in page
    assert 'hx-post="/proposals/p-2/approve"' in page


def test_a_repeated_proposal_redraws_nothing(client, fake_agent):
    say(fake_agent, "Same as before.", proposal("p-1", supersedes="p-1"))

    page = client.post("/chat/messages", data=FIRST).text

    assert page.count('id="proposal-p-1"') == 1


def test_the_staging_reply_shows_no_markdown_in_the_chat_or_its_history(client, fake_agent):
    say(fake_agent, STAGING_REPLY)

    sent = client.post("/chat/messages", data=FIRST).text
    reopened = client.get("/chat").text

    for page in (sent, reopened):
        assert "<strong>Proposed Sprint Review</strong>" in page
        assert "<li><strong>Title:</strong> Demo Sprint Review</li>" in page
        assert "**" not in page


def test_the_persons_message_stays_as_typed_when_the_chat_is_reopened(client, fake_agent):
    say(fake_agent, "Noted.")
    client.post("/chat/messages", data={**FIRST, "text": "call it **Sprint 14**\n- <b>x</b>"})

    page = client.get("/chat").text

    assert "call it **Sprint 14**" in page
    assert "<strong>Sprint 14</strong>" not in page
    assert "&lt;b&gt;x&lt;/b&gt;" in page and "<li>" not in page
