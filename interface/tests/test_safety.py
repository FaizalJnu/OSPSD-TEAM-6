"""Text from the API, the providers and the model is shown, never run."""

import pytest


def test_pages_send_a_content_security_policy(client):
    headers = client.get("/").headers

    assert "default-src 'self'" in headers["content-security-policy"]
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("path", ["/", "/chat", "/jobs", "/connections"])
def test_pages_have_no_inline_script_or_style_the_policy_would_block(client, path):
    page = client.get(path).text

    assert "<script>" not in page
    assert "<style" not in page
    assert " style=" not in page
    assert "includeIndicatorStyles" in page


def test_api_docs_are_not_served(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_model_reply_and_proposal_text_are_escaped(client, fake_agent):
    from meeting_interface.agent_models import MessageReply
    from meeting_interface.fake_agent import REVIEW, proposal

    hostile = '<script>alert(1)</script><a href="javascript:x">go</a>'
    action = type(REVIEW)(
        REVIEW.kind, REVIEW.operation, {**REVIEW.arguments, "agenda": [hostile], "title": hostile}
    )
    fake_agent.next_reply = MessageReply(
        hostile, "completed", "r", proposal(actions=[action]), None
    )

    page = client.post(
        "/chat/messages", data={"conversation_id": "c-1", "time_zone": "UTC", "text": hostile}
    ).text

    assert "<script>alert(1)" not in page
    assert 'href="javascript:' not in page
    assert page.count("&lt;script&gt;") >= 3


def test_referrer_policy_lets_forms_send_their_origin(client):
    policy = client.get("/").headers["referrer-policy"]

    assert policy == "same-origin"
