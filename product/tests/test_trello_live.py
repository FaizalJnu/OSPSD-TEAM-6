"""A real Trello connection, marked ``provider``. Run it by hand; CI never runs it.

It needs TRELLO_APP_KEY, TRELLO_APP_SECRET and PUBLIC_ORIGIN=http://127.0.0.1:8080 in .env
(any loopback http origin works; without it the test is skipped). The origin (for
(any loopback http origin works; without it the test is skipped). Add that origin
to the Trello app's Allowed Origins.

    uv run --env-file .env pytest -m provider tests/test_trello_live.py -s

The test prints an authorization link and waits up to five minutes. Approve it in
the browser; Trello sends the browser back to PUBLIC_ORIGIN, where the test catches
the callback. The test then checks the token's scope and expiry with
GET /1/tokens/{token} and deletes the token at Trello. Values are never printed.
"""

import os
import threading
import webbrowser
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest

from meeting_prep.api.trello_oauth import API, TRELLO_CALLBACK, TrelloOAuth
from meeting_prep.db.connection_store import Connection

pytestmark = pytest.mark.provider

_NAMES = ("TRELLO_APP_KEY", "TRELLO_APP_SECRET", "PUBLIC_ORIGIN")


def _catch_callback(host: str, port: int) -> tuple[HTTPServer, dict[str, str]]:
    caught: dict[str, str] = {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            url = urlsplit(self.path)
            if url.path == TRELLO_CALLBACK:
                caught.update({k: v[0] for k, v in parse_qs(url.query).items()})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Trello approved. You can close this tab.")

        def log_message(self, format: str, *args: object) -> None:
            pass  # The request line holds the verifier.

    return HTTPServer((host, port), Callback), caught


def test_a_real_trello_connection_has_read_write_scope_and_a_30_day_expiry(capsys):
    missing = [name for name in _NAMES if not os.environ.get(name, "").strip()]
    if missing:
        pytest.skip("missing: " + ", ".join(missing))
    origin = urlsplit(os.environ["PUBLIC_ORIGIN"].strip())
    if origin.scheme != "http" or origin.hostname not in {"127.0.0.1", "localhost"}:
        pytest.skip("PUBLIC_ORIGIN must be a loopback http origin for this test")
    trello = TrelloOAuth(
        os.environ["TRELLO_APP_KEY"].strip(),
        os.environ["TRELLO_APP_SECRET"].strip(),
        f"{origin.scheme}://{origin.netloc}{TRELLO_CALLBACK}",
    )
    server, caught = _catch_callback(origin.hostname, origin.port or 80)
    server.timeout = 300
    request_token, request_secret = trello.request_token()
    url = trello.authorize_url(request_token)
    with capsys.disabled():
        print(f"\nApprove Meeting Prep in Trello:\n{url}\n")
    webbrowser.open(url)
    waiter = threading.Thread(target=server.handle_request)
    waiter.start()
    waiter.join(310)
    server.server_close()
    assert caught.get("oauth_token") == request_token, "no Trello callback arrived"

    token = trello.exchange(request_token, request_secret, caught["oauth_verifier"])
    try:
        account, tokens = trello.account(token)
        info = httpx2.get(
            f"{API}/tokens/{token}",
            params={"fields": "dateExpires,permissions"},
            headers={
                "Authorization": f'OAuth oauth_consumer_key="{trello.app_key}", '
                f'oauth_token="{token}"'
            },
            timeout=10,
        ).json()

        assert account
        assert info["permissions"]
        assert all(p["read"] and p["write"] for p in info["permissions"])
        expires = datetime.fromisoformat(info["dateExpires"])
        assert tokens.expires_at == expires
        assert timedelta(days=29) < expires - datetime.now(UTC) <= timedelta(days=30, minutes=5)
    finally:
        now = datetime.now(UTC)
        trello.revoke(
            Connection("trello", "", (), "connected", {}, now, None, token, refresh_token=None)
        )
