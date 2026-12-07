"""The Trello connection over HTTP, on a fake Trello, with two signed-in test users.

The fake answers the three OAuth 1.0a endpoints and the REST calls the routes make.
It checks each OAuth signature against the secrets it issued, so a request signed
with the wrong secret, or without the verifier, is refused as Trello would.
"""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from hashlib import sha256
from secrets import token_hex
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

import httpx2
import pytest
from fastapi.testclient import TestClient
from issue_tracker_contract import ErrorCode, ServiceError
from oauthlib.oauth1 import Client as OAuth1Client

from meeting_prep.adapters.calendar import EventCalendarAdapter
from meeting_prep.adapters.storage import DocumentStorageAdapter
from meeting_prep.adapters.tracker import IssueTrackerAdapter
from meeting_prep.agent.proposals import REVIEW_MEETING, Action
from meeting_prep.api.connections import GOOGLE_CALENDAR_CALLBACK, GoogleCalendarOAuth
from meeting_prep.api.connections import connections_router as router_for
from meeting_prep.api.providers import (
    CHOOSE_TRELLO_LIST,
    RECONNECT_TRELLO,
    ConnectionResolver,
)
from meeting_prep.api.sign_in import SessionAuth
from meeting_prep.api.trello_oauth import (
    ACCESS_TOKEN_URL,
    AUTHORIZE_URL,
    REQUEST_TOKEN_URL,
    TRELLO_CALLBACK,
    TrelloOAuth,
)
from meeting_prep.api.user_api import build_user_app
from meeting_prep.db.agent_store import AgentStore
from meeting_prep.fakes import FakeCalendar, FakeStorage, FakeTracker
from tests.test_connections import APP_KEY, NOW, ORIGIN, Person, Setup, connect_google, raw
from tests.test_connections import setup as setup
from tests.test_user_api import MEETING, FakeIdentity

APP_SECRET = "trello-app-secret-value"
_TRELLO = "/v1/connections/trello"
_PARAM = re.compile(r'(\w+)="([^"]*)"')


def _board_id() -> str:
    return token_hex(12)


@dataclass
class Account:
    username: str
    boards: dict[str, tuple[str, list[dict[str, str]]]]


@dataclass
class FakeTrello:
    """Trello's OAuth 1.0a endpoints and REST API, for any number of accounts."""

    accounts: dict[str, Account] = field(default_factory=dict)
    request_tokens: dict[str, str] = field(default_factory=dict)  # token -> secret
    verifiers: dict[str, tuple[str, str]] = field(default_factory=dict)  # token -> verifier, who
    tokens: dict[str, str] = field(default_factory=dict)  # access token -> username
    revoked: set[str] = field(default_factory=set)
    calls: list[tuple[str, str]] = field(default_factory=list)
    down: bool = False
    permissions_write: bool = True
    on_delete: Callable[[], None] | None = None

    def add(self, username: str) -> Account:
        list_a, list_b = _board_id(), _board_id()
        board = _board_id()
        account = Account(
            username,
            {board: ("Sprint", [{"id": list_a, "name": "To Do"}, {"id": list_b, "name": "Done"}])},
        )
        self.accounts[username] = account
        return account

    def authorize(self, request_token: str, username: str) -> str:
        """The user approves on trello.com. Returns the verifier sent to the callback."""
        verifier = token_hex(16)
        self.verifiers[request_token] = (verifier, username)
        return verifier

    def client(self) -> httpx2.Client:
        return httpx2.Client(transport=httpx2.MockTransport(self.handle))

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        url = str(request.url)
        self.calls.append((request.method, url.split("?")[0]))
        if self.down:
            raise httpx2.ConnectError("Trello is down")
        header = request.headers.get("authorization", "")
        oauth = {key: unquote(value) for key, value in _PARAM.findall(header)}
        if url == REQUEST_TOKEN_URL:
            if not self._signed(url, oauth, ""):
                return httpx2.Response(401, text="invalid signature")
            token, secret = token_hex(16), token_hex(16)
            self.request_tokens[token] = secret
            body = {"oauth_token": token, "oauth_token_secret": secret}
            return httpx2.Response(
                200, text=urlencode({**body, "oauth_callback_confirmed": "true"})
            )
        if url == ACCESS_TOKEN_URL:
            request_token = oauth.get("oauth_token", "")
            secret = self.request_tokens.pop(request_token, "")
            approved = self.verifiers.pop(request_token, None)
            if (
                not secret
                or approved is None
                or oauth.get("oauth_verifier") != approved[0]
                or not self._signed(url, oauth, secret)
            ):
                return httpx2.Response(401, text="invalid verifier")
            token = "ATTA" + token_hex(32)
            self.tokens[token] = approved[1]
            return httpx2.Response(200, text=urlencode({"oauth_token": token, "x": "y"}))
        return self._api(request, oauth)

    def _signed(self, url: str, oauth: dict[str, str], token_secret: str) -> bool:
        if oauth.get("oauth_consumer_key") != APP_KEY:
            return False
        expected = OAuth1Client(
            APP_KEY,
            APP_SECRET,
            resource_owner_key=oauth.get("oauth_token"),
            resource_owner_secret=token_secret or None,
            callback_uri=oauth.get("oauth_callback"),
            verifier=oauth.get("oauth_verifier"),
            nonce=oauth["oauth_nonce"],
            timestamp=oauth["oauth_timestamp"],
        )
        _, headers, _ = expected.sign(url, http_method="POST")
        signature = dict(_PARAM.findall(headers["Authorization"]))["oauth_signature"]
        return unquote(signature) == oauth.get("oauth_signature")

    def _api(self, request: httpx2.Request, oauth: dict[str, str]) -> httpx2.Response:
        path = request.url.path
        token = oauth.get("oauth_token", "")
        if oauth.get("oauth_consumer_key") != APP_KEY or token not in self.tokens:
            return httpx2.Response(401, text="invalid key")
        if token in self.revoked:
            return httpx2.Response(401, text="invalid token")
        account = self.accounts[self.tokens[token]]
        if request.method == "DELETE" and path == f"/1/tokens/{token}":
            if self.on_delete is not None:
                self.on_delete()
            self.revoked.add(token)
            return httpx2.Response(200, json={"_value": None})
        if path == f"/1/tokens/{token}":
            expires = (NOW + timedelta(days=30)).isoformat().replace("+00:00", "Z")
            permissions = [
                {"idModel": "*", "modelType": kind, "read": True, "write": self.permissions_write}
                for kind in ("Board", "Organization")
            ]
            return httpx2.Response(200, json={"dateExpires": expires, "permissions": permissions})
        if path == "/1/members/me":
            return httpx2.Response(200, json={"id": "m" * 24, "username": account.username})
        if path == "/1/members/me/boards":
            boards = [{"id": key, "name": name} for key, (name, _) in account.boards.items()]
            return httpx2.Response(200, json=boards)
        board = re.fullmatch(r"/1/boards/([0-9a-f]{24})/lists", path)
        if board:
            if board.group(1) not in account.boards:
                return httpx2.Response(401, text="unauthorized permission requested")
            return httpx2.Response(200, json=account.boards[board.group(1)][1])
        return httpx2.Response(404, text="not found")


@dataclass
class Rig:
    client: TestClient
    trello: FakeTrello
    trackers: dict[str, FakeTracker]
    built: list[tuple[str, str, str]]


def _headers(person: Person) -> dict[str, str]:
    return {"Authorization": f"Bearer {person.session}"}


@pytest.fixture
def rig(setup: Setup) -> Rig:
    trello = FakeTrello()
    trello.add("alice-trello")
    trello.add("bob-trello")
    trackers: dict[str, FakeTracker] = {}
    built: list[tuple[str, str, str]] = []

    def tracker_for(key: str, token: str, list_id: str) -> IssueTrackerAdapter:
        built.append((key, token, list_id))
        return IssueTrackerAdapter(trackers.setdefault(token, FakeTracker()))

    auth = SessionAuth(setup.identity, ORIGIN, clock=lambda: NOW)
    resolver = ConnectionResolver(
        setup.store,
        DocumentStorageAdapter(FakeStorage()),
        trello_app_key=APP_KEY,
        tracker_for=tracker_for,
        calendar_for=lambda _connection: EventCalendarAdapter(FakeCalendar()),
        clock=lambda: NOW,
    )
    routes = router_for(
        auth,
        setup.store,
        GoogleCalendarOAuth("test-web", "test-secret", ORIGIN + GOOGLE_CALENDAR_CALLBACK),
        TrelloOAuth(APP_KEY, APP_SECRET, ORIGIN + TRELLO_CALLBACK, http=trello.client()),
    )
    app = build_user_app(
        auth, FakeIdentity(), AgentStore(setup.engine), resolver.for_user, provider_routes=routes
    )
    client = TestClient(app, base_url=ORIGIN, follow_redirects=False)
    return Rig(client, trello, trackers, built)


def _start(rig: Rig, person: Person) -> str:
    response = rig.client.post(_TRELLO + "/start", headers=_headers(person))
    assert response.status_code == 200
    url: str = response.json()["authorization_url"]
    return parse_qs(urlsplit(url).query)["oauth_token"][0]


def _callback(rig: Rig, person: Person, request_token: str, verifier: str) -> httpx2.Response:
    return rig.client.get(
        TRELLO_CALLBACK,
        params={"oauth_token": request_token, "oauth_verifier": verifier},
        headers=_headers(person),
    )


def _connect(rig: Rig, person: Person, username: str) -> str:
    request_token = _start(rig, person)
    verifier = rig.trello.authorize(request_token, username)
    assert _callback(rig, person, request_token, verifier).status_code == 303
    return [t for t, who in rig.trello.tokens.items() if who == username][-1]


def _summary(rig: Rig, person: Person) -> dict[str, object] | None:
    listing = rig.client.get("/v1/connections", headers=_headers(person)).json()["connections"]
    return next((c for c in listing if c["provider"] == "trello"), None)


def _choose_first_list(rig: Rig, person: Person) -> tuple[str, str]:
    [board] = rig.client.get(_TRELLO + "/boards", headers=_headers(person)).json()["boards"]
    lists = rig.client.get(f"{_TRELLO}/boards/{board['id']}/lists", headers=_headers(person))
    chosen = lists.json()["lists"][0]
    body = {"board_id": board["id"], "list_id": chosen["id"]}
    assert rig.client.put(_TRELLO + "/list", json=body, headers=_headers(person)).status_code == 200
    return board["id"], chosen["id"]


# Start.


def test_start_sends_the_user_to_trello_and_saves_the_request_token_for_this_session(setup, rig):
    response = rig.client.post(_TRELLO + "/start", headers=_headers(setup.alice))

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    url = response.json()["authorization_url"]
    assert url.startswith(AUTHORIZE_URL + "?")
    query = parse_qs(urlsplit(url).query)
    assert query["name"] == ["Meeting Prep"]
    assert query["scope"] == ["read,write"]
    assert query["expiration"] == ["30days"]
    request_token = query["oauth_token"][0]
    [(user_id, session_digest, sealed)] = raw(
        setup,
        "SELECT user_id, session_digest, secret FROM connection_challenges "
        "WHERE provider = 'trello' AND digest = :digest",
        digest=sha256(request_token.encode()).hexdigest(),
    )
    assert user_id == setup.alice.id
    assert session_digest == sha256(setup.alice.session.encode()).hexdigest()
    assert rig.trello.request_tokens[request_token] not in str(sealed)
    assert rig.client.post(_TRELLO + "/start").status_code == 401


def test_start_reports_an_unreachable_trello(setup, rig):
    rig.trello.down = True

    response = rig.client.post(_TRELLO + "/start", headers=_headers(setup.alice))

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "provider_unavailable"
    assert raw(setup, "SELECT * FROM connection_challenges") == []


# Callback.


def test_the_callback_stores_the_token_encrypted_and_lists_the_connection(setup, rig):
    request_token = _start(rig, setup.alice)
    request_secret = rig.trello.request_tokens[request_token]
    verifier = rig.trello.authorize(request_token, "alice-trello")

    response = _callback(rig, setup.alice, request_token, verifier)

    assert response.status_code == 303
    assert response.headers["location"] == ORIGIN + "/connections"
    [token] = rig.trello.tokens
    connection = setup.store.get(setup.alice.id, "trello")
    assert connection is not None and connection.access_token == token
    dump = "\n".join(
        str(row)
        for table in ("provider_connections", "connection_challenges")
        for row in raw(setup, f"SELECT * FROM {table}")
    )
    for secret in (token, request_secret, verifier, APP_SECRET):
        assert secret not in dump
    assert raw(setup, "SELECT * FROM connection_challenges") == []
    summary = _summary(rig, setup.alice)
    assert summary is not None
    assert summary["account"] == "alice-trello"
    assert summary["status"] == "connected"
    assert summary["scopes"] == ["read", "write"]
    assert summary["settings"] == {}
    assert summary["expires_at"] == (NOW + timedelta(days=30)).isoformat()
    assert _summary(rig, setup.bob) is None


def test_wrong_user_wrong_session_reused_and_unknown_request_tokens_are_refused(setup, rig):
    request_token = _start(rig, setup.alice)
    verifier = rig.trello.authorize(request_token, "alice-trello")
    alice_again = Person(setup.alice.id, setup.identity.issue("alice", "alice@example.org", NOW))

    refused = [
        _callback(rig, setup.bob, request_token, verifier),
        _callback(rig, alice_again, request_token, verifier),
        _callback(rig, setup.alice, token_hex(16), verifier),
        _callback(rig, setup.alice, "not a token", verifier),
    ]

    for response in refused:
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "invalid_connection_state"
    assert ("POST", ACCESS_TOKEN_URL) not in rig.trello.calls
    assert raw(setup, "SELECT * FROM provider_connections") == []
    # The refusals did not use up Alice's request token.
    assert _callback(rig, setup.alice, request_token, verifier).status_code == 303
    reused = _callback(rig, setup.alice, request_token, verifier)
    assert reused.status_code == 400
    assert reused.json()["error"]["code"] == "invalid_connection_state"
    assert rig.trello.calls.count(("POST", ACCESS_TOKEN_URL)) == 1
    assert setup.store.get(setup.bob.id, "trello") is None


def test_a_denied_or_read_only_grant_is_rejected_and_nothing_is_stored(setup, rig):
    request_token = _start(rig, setup.alice)
    missing = _callback(rig, setup.alice, request_token, "")
    assert missing.json()["error"]["code"] == "connection_rejected"

    rig.trello.permissions_write = False
    request_token = _start(rig, setup.alice)
    verifier = rig.trello.authorize(request_token, "alice-trello")
    read_only = _callback(rig, setup.alice, request_token, verifier)

    assert read_only.status_code == 400
    assert read_only.json()["error"]["code"] == "connection_rejected"
    assert setup.store.get(setup.alice.id, "trello") is None


# List picker.


def test_the_list_picker_reads_the_users_boards_and_lists_and_saves_the_choice(setup, rig):
    _connect(rig, setup.alice, "alice-trello")
    alice = _headers(setup.alice)
    [(board_id, (_, lists))] = rig.trello.accounts["alice-trello"].boards.items()

    boards = rig.client.get(_TRELLO + "/boards", headers=alice)
    assert boards.json() == {"boards": [{"id": board_id, "name": "Sprint"}]}
    listed = rig.client.get(f"{_TRELLO}/boards/{board_id}/lists", headers=alice)
    assert listed.json() == {"lists": lists}

    chosen = rig.client.put(
        _TRELLO + "/list", json={"board_id": board_id, "list_id": lists[1]["id"]}, headers=alice
    )

    assert chosen.status_code == 200
    connection = chosen.json()["connection"]
    assert connection["settings"] == {
        "board_id": board_id,
        "list_id": lists[1]["id"],
        "list_name": "Done",
        "board_name": "Sprint",
    }
    assert _summary(rig, setup.alice) == connection


def test_the_picker_refuses_boards_and_lists_the_user_cannot_see(setup, rig):
    _connect(rig, setup.alice, "alice-trello")
    alice = _headers(setup.alice)
    [(alice_board, (_, alice_lists))] = rig.trello.accounts["alice-trello"].boards.items()
    [(bob_board, (_, bob_lists))] = rig.trello.accounts["bob-trello"].boards.items()

    other_board = rig.client.get(f"{_TRELLO}/boards/{bob_board}/lists", headers=alice)
    other_list = rig.client.put(
        _TRELLO + "/list",
        json={"board_id": alice_board, "list_id": bob_lists[0]["id"]},
        headers=alice,
    )
    bad_id = rig.client.put(
        _TRELLO + "/list", json={"board_id": "x", "list_id": alice_lists[0]["id"]}, headers=alice
    )

    assert other_board.status_code == 404 and other_board.json()["error"]["code"] == "not_found"
    assert other_list.status_code == 404
    assert bad_id.status_code == 400
    summary = _summary(rig, setup.alice)
    assert summary is not None and summary["status"] == "connected"
    assert summary["settings"] == {}


def test_another_user_cannot_reach_this_connection(setup, rig):
    _connect(rig, setup.alice, "alice-trello")
    board_id, list_id = _choose_first_list(rig, setup.alice)
    bob = _headers(setup.bob)

    for response in (
        rig.client.get(_TRELLO + "/boards", headers=bob),
        rig.client.get(f"{_TRELLO}/boards/{board_id}/lists", headers=bob),
        rig.client.put(
            _TRELLO + "/list", json={"board_id": board_id, "list_id": list_id}, headers=bob
        ),
    ):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_connected"
    assert rig.client.delete(_TRELLO, headers=bob).status_code == 204
    assert rig.client.get(_TRELLO + "/boards").status_code == 401
    alice = setup.store.get(setup.alice.id, "trello")
    assert alice is not None and alice.settings["list_id"] == list_id
    assert not any(method == "DELETE" for method, _ in rig.trello.calls)


def test_reconnecting_the_same_account_keeps_the_list(setup, rig):
    _connect(rig, setup.alice, "alice-trello")
    _, list_id = _choose_first_list(rig, setup.alice)

    _connect(rig, setup.alice, "alice-trello")
    kept = setup.store.get(setup.alice.id, "trello")
    _connect(rig, setup.alice, "bob-trello")
    other_account = setup.store.get(setup.alice.id, "trello")

    assert kept is not None and kept.settings["list_id"] == list_id
    assert other_account is not None and other_account.settings == {}


def test_reconnecting_deletes_the_old_token_at_trello_after_storing_the_new_one(setup, rig):
    old = _connect(rig, setup.alice, "alice-trello")
    stored_during_delete: list[str | None] = []

    def record() -> None:
        connection = setup.store.get(setup.alice.id, "trello")
        stored_during_delete.append(connection.access_token if connection else None)

    rig.trello.on_delete = record
    new = _connect(rig, setup.alice, "alice-trello")

    assert old in rig.trello.revoked and new not in rig.trello.revoked
    assert stored_during_delete == [new]
    connection = setup.store.get(setup.alice.id, "trello")
    assert connection is not None and connection.access_token == new


def test_a_failed_delete_of_the_old_token_keeps_the_new_connection(setup, rig, caplog):
    old = _connect(rig, setup.alice, "alice-trello")

    def fail() -> None:
        raise httpx2.ConnectError("Trello is down")

    rig.trello.on_delete = fail
    caplog.set_level(logging.WARNING)
    new = _connect(rig, setup.alice, "alice-trello")

    connection = setup.store.get(setup.alice.id, "trello")
    assert connection is not None and connection.access_token == new
    assert old not in rig.trello.revoked
    assert "old Trello token could not be deleted" in caplog.text
    assert old not in caplog.text and new not in caplog.text


# Scenario 1 through the resolver.


def _approved(setup: Setup, person: Person) -> tuple[str, dict[str, str]]:
    proposals = AgentStore(setup.engine)
    conversation = proposals.create_conversation(person.id, "UTC", NOW)
    proposal = proposals.create_proposal(
        person.id, conversation.id, None, [Action(REVIEW_MEETING, MEETING)], NOW
    )
    approval = proposals.approve(person.id, proposal, NOW)
    route = f"/v1/proposals/{proposal.id}/execute"
    return route, {"approval_id": approval.id, "proposal_hash": proposal.hash}


def test_scenario_1_waits_for_a_list_then_creates_exactly_one_card(setup, rig):
    token = _connect(rig, setup.alice, "alice-trello")
    connect_google(setup.store, setup.alice.id, NOW + timedelta(hours=1))
    alice = _headers(setup.alice)
    route, body = _approved(setup, setup.alice)

    waiting = rig.client.post(route, json=body, headers=alice)
    assert waiting.status_code == 503
    assert waiting.json()["error"]["message"] == CHOOSE_TRELLO_LIST
    issues = rig.client.get("/v1/issues/open", headers=alice)
    assert issues.json()["error"]["message"] == CHOOSE_TRELLO_LIST
    assert rig.built == []

    _, list_id = _choose_first_list(rig, setup.alice)
    executed = rig.client.post(route, json=body, headers=alice)

    assert executed.status_code == 200
    assert executed.json()["outcomes"][0]["status"] == "succeeded"
    assert rig.built == [(APP_KEY, token, list_id)]
    assert len(rig.trackers[token].list_issues(limit=10)) == 1
    assert rig.client.post(route, json=body, headers=alice).json() == executed.json()
    assert len(rig.trackers[token].list_issues(limit=10)) == 1


# Disconnect.


def test_disconnect_deletes_the_token_at_trello_then_removes_the_connection(setup, rig):
    token = _connect(rig, setup.alice, "alice-trello")
    stored_during_delete: list[bool] = []
    rig.trello.on_delete = lambda: stored_during_delete.append(
        setup.store.get(setup.alice.id, "trello") is not None
    )

    response = rig.client.delete(_TRELLO, headers=_headers(setup.alice))

    assert response.status_code == 204
    assert ("DELETE", f"https://api.trello.com/1/tokens/{token}") in rig.trello.calls
    assert token in rig.trello.revoked
    assert stored_during_delete == [True]
    assert setup.store.get(setup.alice.id, "trello") is None
    assert rig.client.delete(_TRELLO, headers=_headers(setup.alice)).status_code == 204


def test_an_already_invalid_token_is_still_removed(setup, rig):
    token = _connect(rig, setup.alice, "alice-trello")
    rig.trello.revoked.add(token)

    response = rig.client.delete(_TRELLO, headers=_headers(setup.alice))

    assert response.status_code == 204
    assert setup.store.get(setup.alice.id, "trello") is None


def test_an_unreachable_trello_keeps_the_connection_for_a_retry(setup, rig):
    _connect(rig, setup.alice, "alice-trello")
    rig.trello.down = True

    response = rig.client.delete(_TRELLO, headers=_headers(setup.alice))

    assert response.status_code == 503
    assert response.json()["error"] == {
        "code": "provider_unavailable",
        "message": "Trello could not be disconnected. Try again.",
    }
    assert setup.store.get(setup.alice.id, "trello") is not None
    rig.trello.down = False
    assert rig.client.delete(_TRELLO, headers=_headers(setup.alice)).status_code == 204
    assert setup.store.get(setup.alice.id, "trello") is None


# A revoked or expired token.


def test_a_401_from_the_picker_marks_the_connection_for_reconnection(setup, rig):
    token = _connect(rig, setup.alice, "alice-trello")
    rig.trello.revoked.add(token)

    response = rig.client.get(_TRELLO + "/boards", headers=_headers(setup.alice))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "reconnect_required"
    summary = _summary(rig, setup.alice)
    assert summary is not None and summary["status"] == "needs_attention"
    _connect(rig, setup.alice, "alice-trello")
    summary = _summary(rig, setup.alice)
    assert summary is not None and summary["status"] == "connected"


def test_a_401_while_using_the_tracker_marks_the_connection_for_reconnection(setup, rig):
    token = _connect(rig, setup.alice, "alice-trello")
    _choose_first_list(rig, setup.alice)
    rig.trackers[token] = tracker = FakeTracker()
    unauthorized = ServiceError(
        ErrorCode.ACCESS_DENIED, "denied", provider_involved=True, cause="provider_status=401"
    )
    tracker.failures.fail_next("list_issues", unauthorized)
    alice = _headers(setup.alice)

    first = rig.client.get("/v1/issues/open", headers=alice)
    then = rig.client.get("/v1/issues/open", headers=alice)

    assert first.status_code == 403
    summary = _summary(rig, setup.alice)
    assert summary is not None and summary["status"] == "needs_attention"
    assert then.status_code == 503
    assert then.json()["error"]["message"] == RECONNECT_TRELLO


def test_a_403_while_using_the_tracker_leaves_the_connection_alone(setup, rig):
    token = _connect(rig, setup.alice, "alice-trello")
    _choose_first_list(rig, setup.alice)
    rig.trackers[token] = tracker = FakeTracker()
    forbidden = ServiceError(
        ErrorCode.ACCESS_DENIED, "denied", provider_involved=True, cause="provider_status=403"
    )
    tracker.failures.fail_next("list_issues", forbidden)

    assert rig.client.get("/v1/issues/open", headers=_headers(setup.alice)).status_code == 403
    summary = _summary(rig, setup.alice)
    assert summary is not None and summary["status"] == "connected"


# Logs.


def test_no_token_secret_or_verifier_reaches_the_logs(setup, rig, caplog):
    caplog.set_level(logging.DEBUG)
    request_token = _start(rig, setup.alice)
    request_secret = rig.trello.request_tokens[request_token]
    verifier = rig.trello.authorize(request_token, "alice-trello")
    assert _callback(rig, setup.alice, request_token, verifier).status_code == 303
    [token] = rig.trello.tokens
    _choose_first_list(rig, setup.alice)
    rig.trello.down = True
    rig.client.delete(_TRELLO, headers=_headers(setup.alice))
    rig.trello.down = False
    rig.client.delete(_TRELLO, headers=_headers(setup.alice))

    # The test client's own request lines (to ORIGIN) stand for the browser, not our logs.
    ours = [r for r in caplog.records if ORIGIN not in r.getMessage()]
    assert ours
    logged = "\n".join(f"{r.getMessage()} {r.__dict__}" for r in ours)
    assert "/1/tokens/[hidden]" in logged
    for secret in (token, request_token, request_secret, verifier, APP_SECRET, setup.alice.session):
        assert secret not in logged
