"""Public API guidance survives the real HTTP client and reaches the agent's tools."""

import asyncio

import httpx2
import pytest

from meeting_prep.agent.api_client import ApiError
from meeting_prep.agent.http_api import HttpApiClient
from meeting_prep.agent.proposals import REVIEW_MEETING, Action, Proposal
from meeting_prep.agent.tools import ToolError
from meeting_prep.agent.tools_meeting import meeting_tools
from meeting_prep.api.providers import CHOOSE_TRELLO_LIST, RECONNECT_TRELLO, UserProviders
from meeting_prep.api.user_api import build_user_app
from tests.test_user_api import MEETING, NOW, ORIGIN, FakeIdentity, signed_in_token
from tests.test_user_api import setup as setup


def no_proposal(_actions: tuple[Action, ...]) -> Proposal:
    pytest.fail("A failed read must not create a proposal.")


@pytest.mark.parametrize(
    ("tool_name", "hint"),
    [
        ("list_open_issues", CHOOSE_TRELLO_LIST),
        ("list_open_issues", RECONNECT_TRELLO),
        ("list_upcoming_events", "Connect your calendar first."),
    ],
)
def test_connection_guidance_reaches_the_tool_through_the_real_user_api(setup, tool_name, hint):
    _, identities, auth, proposals, providers, _ = setup
    token, user = signed_in_token(identities, "alice")
    owned = UserProviders(storage=providers(user).storage, tracker_hint=hint)
    app = build_user_app(auth, FakeIdentity(), proposals, lambda _user: owned)
    client = HttpApiClient(ORIGIN, lambda _user: token, transport=httpx2.ASGITransport(app=app))
    registry = meeting_tools(client, user, no_proposal, lambda: NOW)
    tool, arguments = registry.validate(tool_name, "{}")

    with pytest.raises(ToolError) as raised:
        asyncio.run(tool.handler(arguments))

    assert raised.value.code == "provider_unavailable"
    assert raised.value.message == hint


@pytest.mark.parametrize("message", [None, "", "  ", 7, {"private": "not public text"}])
def test_invalid_error_messages_keep_the_generic_fallback(message):
    def respond(_request):
        return httpx2.Response(
            503, json={"error": {"code": "provider_unavailable", "message": message}}
        )

    client = HttpApiClient(ORIGIN, lambda _user: "session", transport=httpx2.MockTransport(respond))

    with pytest.raises(ApiError) as raised:
        asyncio.run(client.list_open_issues("alice", 10))

    assert raised.value.code == "provider_unavailable"
    assert raised.value.message == "The meeting API could not complete this operation."
    assert raised.value.may_have_applied is False


@pytest.mark.parametrize("may_have_applied", [None, True, False])
def test_a_write_error_keeps_its_uncertain_outcome(setup, may_have_applied):
    _, identities, _, proposals, _, _ = setup
    token, user = signed_in_token(identities, "alice")
    conversation = proposals.create_conversation(user, "UTC", NOW)
    proposal = proposals.create_proposal(
        user, conversation.id, None, [Action(REVIEW_MEETING, MEETING)], NOW
    )
    approval = proposals.approve(user, proposal, NOW)

    def respond(_request):
        payload = {"error": {"code": "provider_unavailable", "message": "Try again later."}}
        if may_have_applied is not None:
            payload["may_have_applied"] = may_have_applied
        return httpx2.Response(503, json=payload)

    client = HttpApiClient(ORIGIN, lambda _user: token, transport=httpx2.MockTransport(respond))

    with pytest.raises(ApiError) as raised:
        asyncio.run(client.execute(user, proposal, approval))

    assert raised.value.message == "Try again later."
    assert raised.value.may_have_applied is (may_have_applied is not False)
