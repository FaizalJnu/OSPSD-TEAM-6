"""The Connections page: connect, reconnect, disconnect, and the Trello list picker."""

import json

import httpx2 as httpx
import pytest
from markupsafe import escape

from meeting_interface.connections_client import (
    Connection,
    ConnectionsError,
    HttpConnectionsClient,
)
from meeting_interface.messages import CONNECTION_HELP
from tests.conftest import ORIGIN, TOKEN

FROM_HERE = {"Origin": ORIGIN}
BOARD, LIST = "b" * 24, "l" * 24


# --- The page -----------------------------------------------------------------------


def test_signed_out_page_asks_to_sign_in_and_calls_nothing(anon, fake_connections):
    page = anon.get("/connections").text

    assert "Sign in to connect" in page
    assert fake_connections.calls == []


def test_not_connected_offers_connect_for_both_providers(client):
    page = client.get("/connections").text

    assert page.count('data-status="not_connected"') == 2
    assert 'action="/connections/google_calendar/connect"' in page
    assert 'action="/connections/trello/connect"' in page
    assert "storage needs no connection" in page


def test_connected_shows_the_account_and_disconnect(client, fake_connections):
    """Calendar renews itself, so it has no date to show (#275)."""
    fake_connections.connections["google_calendar"] = Connection(
        "google_calendar", "a@example.com", "connected"
    )

    page = client.get("/connections").text

    assert 'data-provider="google_calendar" data-status="connected"' in page
    assert "Connected as <strong>a@example.com</strong>" in page
    assert "Access lasts until" not in page
    assert 'action="/connections/google_calendar/disconnect"' in page
    assert 'action="/connections/google_calendar/connect"' not in page


def test_a_connection_that_ends_shows_the_date(client, fake_connections):
    fake_connections.connections["trello"] = Connection(
        "trello", "me", "connected", expires_at="2027-01-15T10:00:00+00:00"
    )

    page = client.get("/connections").text

    assert "Access lasts until 2027-01-15. Reconnect after that." in page


def test_needs_attention_offers_reconnect(client, fake_connections):
    fake_connections.connections["trello"] = Connection("trello", "me", "needs_attention")

    page = client.get("/connections").text

    assert 'data-status="needs_attention"' in page
    assert "Needs attention" in page
    assert ">Reconnect<" in page


def test_trello_without_a_list_asks_to_choose_one(client, fake_connections):
    fake_connections.connections["trello"] = Connection("trello", "me", "connected")

    page = client.get("/connections").text

    assert "Choose a list" in page
    assert 'hx-get="/connections/trello/boards"' in page


def test_account_names_are_escaped(client, fake_connections):
    fake_connections.connections["trello"] = Connection("trello", "<b>x</b>", "connected")

    page = client.get("/connections").text

    assert "<b>x</b>" not in page
    assert "&lt;b&gt;x&lt;/b&gt;" in page


def test_the_session_is_forwarded_and_never_shown(client, fake_connections):
    page = client.get("/connections").text

    assert fake_connections.calls == [("summaries", TOKEN, "")]
    assert TOKEN not in page


@pytest.mark.parametrize("code", sorted(CONNECTION_HELP))
def test_each_error_in_the_query_has_a_next_step(client, code):
    page = client.get("/connections", params={"error": code}).text

    assert str(escape(CONNECTION_HELP[code].next_step)) in page


def test_a_failing_list_still_renders_with_the_reason(client, fake_connections):
    fake_connections.next_error = ConnectionsError("provider_unavailable", "x")

    page = client.get("/connections").text

    assert str(escape(CONNECTION_HELP["provider_unavailable"].next_step)) in page


# --- Connect and disconnect -----------------------------------------------------------


def test_connect_sends_the_browser_to_the_providers_page(client, fake_connections):
    response = client.post(
        "/connections/google_calendar/connect", headers=FROM_HERE, follow_redirects=False
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/connections?connected=google_calendar"
    assert ("start", TOKEN, "google_calendar") in fake_connections.calls


@pytest.mark.parametrize("action", ["connect", "disconnect"])
@pytest.mark.parametrize("origin", [{"Origin": "https://evil.example"}, {}])
def test_a_post_from_another_site_is_refused(client, fake_connections, action, origin):
    response = client.post(f"/connections/trello/{action}", headers=origin, follow_redirects=False)

    assert response.status_code == 403
    assert fake_connections.calls == []


def test_disconnect_removes_it_and_returns_to_the_page(client, fake_connections):
    fake_connections.connections["trello"] = Connection("trello", "me", "connected")

    response = client.post(
        "/connections/trello/disconnect", headers=FROM_HERE, follow_redirects=False
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/connections"
    assert "trello" not in fake_connections.connections


def test_a_failed_disconnect_says_to_try_again(client, fake_connections):
    fake_connections.next_error = ConnectionsError("provider_unavailable", "x")

    page = client.post("/connections/trello/disconnect", headers=FROM_HERE).text

    assert str(escape(CONNECTION_HELP["provider_unavailable"].next_step)) in page


def test_an_unknown_provider_is_404(client, fake_connections):
    response = client.post("/connections/github/connect", headers=FROM_HERE)

    assert response.status_code == 404
    assert fake_connections.calls == []


def test_signed_out_connect_calls_nothing(anon, fake_connections):
    response = anon.post("/connections/trello/connect", headers=FROM_HERE)

    assert response.status_code == 401
    assert fake_connections.calls == []


# --- Trello list picker -----------------------------------------------------------------


def test_trello_boards_then_lists_then_choose(client, fake_connections):
    fake_connections.connections["trello"] = Connection("trello", "me", "connected")

    boards = client.get("/connections/trello/boards").text
    lists = client.get("/connections/trello/lists", params={"board_id": BOARD}).text
    chosen = client.post(
        "/connections/trello/list",
        data={"board_id": BOARD, "list_id": LIST},
        headers=FROM_HERE,
        follow_redirects=False,
    )
    page = client.get("/connections").text

    assert "Team 6 board" in boards and f'value="{BOARD}"' in boards
    assert "Reviews" in lists and 'action="/connections/trello/list"' in lists
    assert chosen.status_code == 303
    assert "New cards go to the list <strong>To do</strong>" in page


def test_choosing_a_list_from_another_site_is_refused(client, fake_connections):
    response = client.post(
        "/connections/trello/list",
        data={"board_id": BOARD, "list_id": LIST},
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403
    assert fake_connections.calls == []


# --- HttpConnectionsClient ------------------------------------------------------------


def recording(status: int, body: object | None):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if status == 204:
            return httpx.Response(204)
        return httpx.Response(status, json=body)

    client = httpx.Client(base_url="https://api.test", transport=httpx.MockTransport(handler))
    return seen, HttpConnectionsClient(client)


def test_client_lists_with_the_bearer_session():
    seen, api = recording(
        200,
        {
            "connections": [
                {
                    "provider": "trello",
                    "account": "me",
                    "scopes": ["read", "write"],
                    "status": "connected",
                    "settings": {"list_id": LIST, "list_name": "To do"},
                    "connected_at": "2026-12-01T00:00:00+00:00",
                    "expires_at": None,
                }
            ]
        },
    )

    found = api.summaries(TOKEN)

    assert seen[0].url.path == "/v1/connections"
    assert seen[0].headers["authorization"] == f"Bearer {TOKEN}"
    assert found[0].settings["list_name"] == "To do"


def test_client_start_disconnect_and_choose_use_the_documented_routes():
    seen, api = recording(200, {"authorization_url": "https://accounts.google.com/x"})
    assert api.start(TOKEN, "google_calendar") == "https://accounts.google.com/x"
    _, deleting = recording(204, None)
    deleting.disconnect(TOKEN, "trello")
    choosing_seen, choosing = recording(200, {"connection": {}})
    choosing.choose_list(TOKEN, BOARD, LIST)

    assert (seen[0].method, seen[0].url.path) == ("POST", "/v1/connections/google_calendar/start")
    assert choosing_seen[0].method == "PUT"
    assert choosing_seen[0].url.path == "/v1/connections/trello/list"
    assert json.loads(choosing_seen[0].content) == {"board_id": BOARD, "list_id": LIST}


def test_client_turns_errors_and_bad_replies_into_connections_error():
    _, refused = recording(
        400, {"error": {"code": "connection_rejected", "message": "Authorize access"}}
    )
    _, garbled = recording(502, None)

    with pytest.raises(ConnectionsError) as rejected:
        refused.start(TOKEN, "trello")
    with pytest.raises(ConnectionsError) as bad:
        garbled.summaries(TOKEN)

    assert rejected.value.code == "connection_rejected"
    assert bad.value.code == "bad_response"
