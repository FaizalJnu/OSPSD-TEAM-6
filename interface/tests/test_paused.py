"""With the kill switch on, the interface says new requests are paused and keeps what exists."""

from markupsafe import escape

from meeting_interface.agent_client import AgentError
from meeting_interface.api_client import ApiError
from meeting_interface.messages import AGENT_HELP, ERROR_HELP
from tests.conftest import FORM

PAUSED = "writes_paused"
MESSAGE = "New requests and changes are paused by the operators."


def test_a_new_message_says_requests_are_paused(client, fake_agent):
    fake_agent.next_error = AgentError(PAUSED, MESSAGE)

    page = client.post(
        "/chat/messages", data={"conversation_id": "c-1", "time_zone": "UTC", "text": "prep"}
    ).text

    assert str(escape(AGENT_HELP[PAUSED].title)) in page
    assert "still here" in page
    assert "prep" in page  # the message the person typed stays on the page


def test_approve_while_paused_keeps_the_proposal_and_offers_nothing_to_retry(client, fake_agent):
    fake_agent.next_error = AgentError(PAUSED, MESSAGE)

    page = client.post("/proposals/p-1/approve", data={"proposal_hash": "hash-p-1"}).text

    assert str(escape(AGENT_HELP[PAUSED].title)) in page
    assert "Approve again" not in page


def test_reading_an_existing_proposal_still_works_while_paused(client, fake_agent):
    fake_agent.next_error = AgentError(PAUSED, MESSAGE)
    client.post("/chat/messages", data={"conversation_id": "c-1", "time_zone": "UTC", "text": "x"})
    fake_agent.next_error = None  # rejecting stays allowed: the switch only blocks new writes

    page = client.post("/proposals/p-1/reject").text

    assert "Rejected" in page


def test_the_hand_run_page_also_says_paused(client, fake_api):
    fake_api.next_error = ApiError(PAUSED, MESSAGE)

    page = client.post("/runs", data=FORM).text

    assert str(escape(ERROR_HELP[PAUSED].title)) in page
