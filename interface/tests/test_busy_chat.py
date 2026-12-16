"""#255: a short shared budget wait should not mean retyping a message."""

import json

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from meeting_interface.agent_client import HttpAgentClient
from meeting_interface.app import WebSettings, create_app
from tests.conftest import SESSION_COOKIE, TOKEN

TEXT = "Prepare Friday's sprint review at 3 pm from our open issues."
MESSAGE_PATH = "/v1/conversations/c-1/messages"


def refusal(
    seconds: str | None = "13", *, status: int = 429, code: str = "busy", uncertain: bool = False
) -> httpx.Response:
    return httpx.Response(
        status,
        json={"error": {"code": code, "message": code, "may_have_applied": uncertain}},
        headers={"Retry-After": seconds} if seconds is not None else {},
    )


def answer(stop: str = "completed") -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "reply": "Ready to review" if stop == "completed" else None,
            "stop_reason": stop,
            "run_id": "r-1",
            "proposal": None,
        },
    )


@pytest.fixture
def chat(fake_auth, monkeypatch):
    attempts: list[httpx.Request] = []
    waits: list[int] = []
    responses: list[httpx.Response | httpx.ReadTimeout] = []

    async def record_wait(seconds: int) -> None:
        waits.append(seconds)

    def handle(request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        if request.url.path == "/v1/conversations":
            return httpx.Response(201, json={"id": "c-1", "messages": []})
        assert request.url.path == MESSAGE_PATH
        response = responses.pop(0)
        if isinstance(response, httpx.ReadTimeout):
            raise response
        return response

    monkeypatch.setattr("meeting_interface.chat.sleep", record_wait)
    agent = HttpAgentClient(
        httpx.Client(base_url="https://agent.test", transport=httpx.MockTransport(handle))
    )
    client = TestClient(create_app(agent, fake_auth, WebSettings(session_cookie=SESSION_COOKIE)))
    client.cookies.set(SESSION_COOKIE, TOKEN)
    return client, attempts, waits, responses


@pytest.mark.parametrize("path", ["/ask", "/chat/messages"])
def test_busy_wait_reuses_one_conversation_and_sends_the_same_message(chat, path):
    client, attempts, waits, responses = chat
    responses.extend([refusal("13"), refusal("47"), answer()])

    result = client.post(path, data={"text": TEXT}, headers={"HX-Request": "true"})

    assert waits == [13, 47]
    assert [r.url.path for r in attempts] == ["/v1/conversations"] + [MESSAGE_PATH] * 3
    assert all(r.headers["Authorization"] == f"Bearer {TOKEN}" for r in attempts)
    assert all(json.loads(r.content) == {"text": TEXT} for r in attempts[1:])
    assert result.cookies["chat_conversation"] == "c-1"
    if path == "/ask":
        assert result.headers["HX-Redirect"] == "/chat"
    else:
        assert result.headers["HX-Trigger"] == "chat-message-sent"
        assert result.text.count("Ready to review") == 1


@pytest.mark.parametrize(
    "response",
    [
        refusal(None),
        refusal("0"),
        refusal("later"),
        refusal("61"),
        refusal(code="rate_limited"),
        refusal(status=503),
        refusal(uncertain=True),
        answer("rate_limited"),
        httpx.Response(502, text="Bad gateway"),
        httpx.ReadTimeout("response lost"),
    ],
)
def test_only_short_definite_pre_run_refusals_are_retried(chat, response):
    client, attempts, waits, responses = chat
    responses.append(response)
    client.post("/chat/messages", data={"text": TEXT, "conversation_id": "c-1"})
    assert not waits
    assert len(attempts) == 1


@pytest.mark.parametrize("delays", [["13", "53"], ["1"] * 5])
def test_repeated_refusals_stop_and_leave_the_draft_in_place(chat, delays):
    client, attempts, waits, responses = chat
    responses.extend(refusal(value) for value in delays)
    result = client.post("/chat/messages", data={"text": TEXT, "conversation_id": "c-1"})

    assert waits == [int(value) for value in delays[:-1]]
    assert len(attempts) == len(delays)
    assert "HX-Trigger" not in result.headers
    assert f"about {delays[-1]} seconds" in result.text


def test_session_revoked_while_waiting_stops_the_retry(chat):
    client, attempts, waits, responses = chat
    responses.extend([refusal(), refusal(status=401, code="unauthorized")])
    result = client.post("/chat/messages", data={"text": TEXT, "conversation_id": "c-1"})

    assert waits == [13]
    assert len(attempts) == 2
    assert "not signed in" in result.text
    assert "HX-Trigger" not in result.headers


def test_dont_resend_after_the_browser_leaves(chat, monkeypatch):
    client, attempts, waits, responses = chat
    responses.append(refusal())

    async def disconnected(_request) -> bool:
        return True

    monkeypatch.setattr("starlette.requests.Request.is_disconnected", disconnected)
    client.post("/chat/messages", data={"text": TEXT, "conversation_id": "c-1"})
    assert waits == [13]
    assert len(attempts) == 1
