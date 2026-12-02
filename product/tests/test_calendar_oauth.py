"""The Calendar connection flow over HTTP, with two signed-in test users."""

from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from fastapi.testclient import TestClient

from meeting_prep.api import sign_in
from meeting_prep.api.connections import (
    CALENDAR_SCOPE,
    GOOGLE_CALENDAR_CALLBACK,
    GoogleCalendarOAuth,
    connections_router,
)
from meeting_prep.api.provider_tokens import GOOGLE_TOKEN_URL, GoogleRefresher
from meeting_prep.api.providers import build_user_providers
from meeting_prep.api.sign_in import SessionAuth
from meeting_prep.api.user_api import build_user_app
from meeting_prep.db.agent_store import AgentStore
from meeting_prep.fakes import FakeCalendar
from tests.test_connections import APP_KEY, NOW, ORIGIN, Person, Setup, connect_google
from tests.test_connections import setup as setup
from tests.test_user_api import FakeIdentity

_LIST = "/v1/connections"
_CALENDAR = _LIST + "/google_calendar"


def _headers(person: Person) -> dict[str, str]:
    return {"Authorization": f"Bearer {person.session}"}


def _app(setup: Setup, *, clock_offset: timedelta = timedelta(0)) -> TestClient:
    moment = NOW + clock_offset
    auth = SessionAuth(setup.identity, ORIGIN, clock=lambda: moment)
    google = GoogleCalendarOAuth("test-web", "test-secret", ORIGIN + GOOGLE_CALENDAR_CALLBACK)
    resolver = build_user_providers(
        {"USER_PROVIDERS": "connections", "TRELLO_APP_KEY": APP_KEY},
        setup.store,
        renew_google=GoogleRefresher("test-web", "test-secret", clock=lambda: moment),
    )
    app = build_user_app(
        auth,
        FakeIdentity(),
        AgentStore(setup.engine),
        resolver,
        provider_routes=connections_router(auth, setup.store, google),
    )
    return TestClient(app, base_url=ORIGIN, follow_redirects=False)


def _start(client: TestClient, person: Person) -> dict[str, list[str]]:
    response = client.post(_CALENDAR + "/start", headers=_headers(person))
    assert response.status_code == 200
    return parse_qs(urlsplit(response.json()["authorization_url"]).query)


def _callback(client: TestClient, person: Person, state: str, code: str = "stub-code"):
    return client.get(
        GOOGLE_CALENDAR_CALLBACK, params={"state": state, "code": code}, headers=_headers(person)
    )


def test_callback_is_scoped_to_the_user_and_session_and_uses_the_state_once(setup, monkeypatch):
    client = _app(setup)
    assert client.get(_LIST).status_code == 401
    query = _start(client, setup.alice)
    assert query["code_challenge_method"] == ["S256"]
    assert query["access_type"] == ["offline"]
    assert CALENDAR_SCOPE in query["scope"][0].split()
    calls = []

    def exchange(url, *, data, timeout):
        assert url == GOOGLE_TOKEN_URL and data["code_verifier"] != query["code_challenge"][0]
        assert data["redirect_uri"] == ORIGIN + GOOGLE_CALENDAR_CALLBACK
        calls.append(data["code"])
        if calls == ["stub-code", "stub-code"]:
            return httpx2.Response(400, json={"error": "invalid_grant"})
        refresh = "replacement-refresh" if data["code"] == "new-code" else "first-refresh"
        return httpx2.Response(
            200,
            json={
                "scope": CALENDAR_SCOPE,
                "access_token": "first-access",
                "refresh_token": refresh,
                "expires_in": 3600,
                "id_token": "account-proof",
            },
        )

    monkeypatch.setattr(httpx2, "post", exchange)
    monkeypatch.setattr(
        sign_in,
        "verify_oauth2_token",
        lambda *args, **kwargs: {
            "nonce": query["nonce"][0],
            "sub": "calendar-account",
            "email": "calendar@example.org",
            "email_verified": True,
        },
    )

    state = query["state"][0]
    other_session = Person(setup.alice.id, setup.identity.issue("alice", "alice@example.org", NOW))
    assert _callback(client, setup.bob, state).status_code == 400
    assert _callback(client, other_session, state).status_code == 400
    assert calls == []
    completed = _callback(client, setup.alice, state)
    assert completed.status_code == 303 and completed.headers["location"] == ORIGIN + "/connections"
    assert _callback(client, setup.alice, state).status_code == 400
    assert calls == ["stub-code"]
    next_state = _start(client, setup.alice)["state"][0]
    assert _callback(client, setup.alice, next_state).status_code == 400

    listing = client.get(_LIST, headers=_headers(setup.alice))
    [connection] = listing.json()["connections"]
    assert connection["account"] == "calendar@example.org"
    assert connection["status"] == "connected"
    assert not any(
        value in listing.text for value in ("first-access", "first-refresh", "stub-code")
    )
    assert client.get(_LIST, headers=_headers(setup.bob)).json() == {"connections": []}
    assert client.delete(_CALENDAR, headers=_headers(setup.bob)).status_code == 204
    saved = setup.store.get(setup.alice.id, "google_calendar")
    assert saved is not None and saved.refresh_token == "first-refresh"
    query = _start(client, setup.alice)
    assert _callback(client, setup.alice, query["state"][0], "new-code").status_code == 303
    renewed = setup.store.get(setup.alice.id, "google_calendar")
    assert renewed is not None and renewed.refresh_token == "replacement-refresh"


def test_expired_grant_needs_reconnect_and_revoked_session_cannot_start(setup, monkeypatch):
    client = _app(setup)
    connect_google(setup.store, setup.alice.id, NOW - timedelta(seconds=1))
    monkeypatch.setattr(
        httpx2, "post", lambda *a, **kw: httpx2.Response(400, json={"error": "invalid_grant"})
    )
    assert client.get("/v1/calendar/upcoming", headers=_headers(setup.alice)).status_code == 503
    [summary] = client.get(_LIST, headers=_headers(setup.alice)).json()["connections"]
    assert summary["status"] == "needs_attention"
    assert _start(client, setup.alice)["state"]
    setup.identity.revoke(setup.alice.session)
    assert client.post(_CALENDAR + "/start", headers=_headers(setup.alice)).status_code == 401


def test_the_calendar_reads_with_the_rotated_token_and_revoke_can_be_retried(setup, monkeypatch):
    from meeting_prep.api import providers

    client = _app(setup)
    connect_google(setup.store, setup.alice.id, NOW - timedelta(seconds=1))
    seen = []
    revoke_attempts = []

    def calendar(token, scopes):
        seen.append((token, scopes))
        return FakeCalendar()

    def call_google(url, *, data, timeout):
        if url == GOOGLE_TOKEN_URL:
            return httpx2.Response(
                200,
                json={
                    "access_token": "rotated-access",
                    "refresh_token": "rotated-refresh",
                    "expires_in": 3600,
                },
            )
        assert url == "https://oauth2.googleapis.com/revoke"
        revoke_attempts.append(data["token"])
        return httpx2.Response(503 if len(revoke_attempts) == 1 else 200)

    monkeypatch.setattr(httpx2, "post", call_google)
    monkeypatch.setattr(providers, "build_user_calendar", calendar)
    alice = _headers(setup.alice)
    bob = _headers(setup.bob)
    assert client.get("/v1/calendar/upcoming", headers=alice).json() == {"events": []}
    assert client.get("/v1/calendar/upcoming", headers=bob).status_code == 503
    assert seen == [("rotated-access", (CALENDAR_SCOPE,))]
    saved = setup.store.get(setup.alice.id, "google_calendar")
    assert saved is not None and saved.refresh_token == "rotated-refresh"

    assert client.delete(_CALENDAR, headers=alice).status_code == 503
    assert setup.store.get(setup.alice.id, "google_calendar") is not None
    assert client.delete(_CALENDAR, headers=alice).status_code == 204
    assert setup.store.get(setup.alice.id, "google_calendar") is None
    assert revoke_attempts == ["rotated-refresh", "rotated-refresh"]


def test_expired_connection_challenge_cannot_be_used(setup, monkeypatch):
    query = _start(_app(setup), setup.alice)

    def never_exchange(*args, **kwargs):
        pytest.fail("an expired challenge reached Google")

    monkeypatch.setattr(httpx2, "post", never_exchange)
    expired = _app(setup, clock_offset=timedelta(minutes=11))
    assert _callback(expired, setup.alice, query["state"][0]).status_code == 400
