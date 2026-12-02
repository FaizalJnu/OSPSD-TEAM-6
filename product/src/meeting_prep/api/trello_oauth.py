"""Connect a signed-in user's Trello with OAuth 1.0a, and read their boards and lists.

``oauthlib`` signs the three OAuth 1.0a requests. Every other Trello call carries our
app key and the user's token in the Authorization header, as Team 4's provider
does, so neither appears in a URL. The one exception is ``/1/tokens/{token}``,
whose path is the token: a log filter hides it from httpx2's request log line.
Errors never carry Trello's response body.
"""

import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from urllib.parse import parse_qsl, urlencode

import httpx2
from oauthlib.oauth1 import Client as OAuth1Client

from meeting_prep.api.provider_tokens import ProviderTokenError
from meeting_prep.db.connection_store import Connection, ConnectionRevoked, Tokens

TRELLO_CALLBACK = "/v1/connections/trello/callback"
TRELLO_SCOPES = ("read", "write")
TRELLO_EXPIRATION = "30days"
TRELLO_APP_NAME = "Meeting Prep"
REQUEST_TOKEN_URL = "https://trello.com/1/OAuthGetRequestToken"
AUTHORIZE_URL = "https://trello.com/1/OAuthAuthorizeToken"
ACCESS_TOKEN_URL = "https://trello.com/1/OAuthGetAccessToken"
API = "https://api.trello.com/1"

_TOKEN_PATH = re.compile(r"(/1/tokens/)[^/?#\s\"]+")


class _HideTokenPaths(logging.Filter):
    """Replace the token in ``/1/tokens/{token}`` URLs before httpx2 logs them."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                _TOKEN_PATH.sub(r"\1[hidden]", str(arg)) if "/1/tokens/" in str(arg) else arg
                for arg in record.args
            )
        return True


logging.getLogger("httpx2").addFilter(_HideTokenPaths())
# oauthlib's debug records list the OAuth parameters, verifier and token included.
logging.getLogger("oauthlib").setLevel(logging.WARNING)


class TrelloRefused(Exception):
    """Trello refused the authorization, or the grant lacks write access."""


class TrelloNotFound(Exception):
    """The board or list does not exist or is not visible to this user."""


@dataclass(frozen=True)
class TrelloOAuth:
    """Our Trello app: its key and secret, and the callback Trello returns users to."""

    app_key: str
    app_secret: str = field(repr=False)
    callback: str
    http: httpx2.Client = field(default_factory=lambda: httpx2.Client(timeout=10), repr=False)

    # OAuth 1.0a.

    def request_token(self) -> tuple[str, str]:
        """A new request token and its secret, with our callback registered."""
        signer = OAuth1Client(self.app_key, self.app_secret, callback_uri=self.callback)
        body = self._oauth(signer, REQUEST_TOKEN_URL)
        token, secret = body.get("oauth_token"), body.get("oauth_token_secret")
        if not token or not secret or body.get("oauth_callback_confirmed") != "true":
            raise ProviderTokenError()
        return token, secret

    def authorize_url(self, request_token: str) -> str:
        query = urlencode(
            {
                "oauth_token": request_token,
                "name": TRELLO_APP_NAME,
                "scope": ",".join(TRELLO_SCOPES),
                "expiration": TRELLO_EXPIRATION,
            }
        )
        return f"{AUTHORIZE_URL}?{query}"

    def exchange(self, request_token: str, request_secret: str, verifier: str) -> str:
        """Trade an authorized request token for the user's access token."""
        signer = OAuth1Client(
            self.app_key,
            self.app_secret,
            resource_owner_key=request_token,
            resource_owner_secret=request_secret,
            verifier=verifier,
        )
        token = self._oauth(signer, ACCESS_TOKEN_URL).get("oauth_token")
        if not token:
            raise ProviderTokenError()
        # The access token secret is only needed to sign OAuth 1.0a requests. The
        # REST API takes the key and token, so the secret is never stored.
        return token

    def _oauth(self, signer: OAuth1Client, url: str) -> dict[str, str]:
        uri, headers, _ = signer.sign(url, http_method="POST")
        try:
            response = self.http.post(uri, headers=headers)
        except httpx2.HTTPError:
            raise ProviderTokenError() from None
        if response.status_code in {400, 401, 403}:
            raise TrelloRefused()
        if response.status_code != 200:
            raise ProviderTokenError()
        return dict(parse_qsl(response.text))

    # The REST API, with the user's token.

    def account(self, token: str) -> tuple[str, Tokens]:
        """The username and expiry of a new token. Refuses a token without write access."""
        info = self._get(token, f"/tokens/{token}", {"fields": "dateExpires,permissions"})
        member = self._get(token, "/members/me", {"fields": "username"})
        if not isinstance(info, dict) or not isinstance(member, dict):
            raise ProviderTokenError()
        username, permissions = member.get("username"), info.get("permissions")
        if not isinstance(username, str) or not username or not isinstance(permissions, list):
            raise ProviderTokenError()
        if not any(isinstance(p, dict) and p.get("write") is True for p in permissions):
            raise TrelloRefused()
        return username, Tokens(token, _expiry(info.get("dateExpires")))

    def boards(self, token: str) -> list[dict[str, str]]:
        return _named(self._get(token, "/members/me/boards", {"filter": "open", "fields": "name"}))

    def lists(self, token: str, board_id: str) -> list[dict[str, str]]:
        return _named(
            self._get(token, f"/boards/{board_id}/lists", {"filter": "open", "fields": "name"})
        )

    def revoke(self, connection: Connection) -> None:
        """Delete the token at Trello. A token Trello no longer accepts counts as deleted."""
        try:
            response = self.http.delete(
                f"{API}/tokens/{connection.access_token}",
                headers=self._auth(connection.access_token),
            )
        except httpx2.HTTPError:
            raise ProviderTokenError() from None
        if response.status_code not in {200, 401, 404}:
            raise ProviderTokenError()

    def _get(self, token: str, path: str, params: Mapping[str, str]) -> Any:
        try:
            response = self.http.get(API + path, params=params, headers=self._auth(token))
            if response.status_code == 200:
                return response.json()
        except httpx2.HTTPError, ValueError:
            raise ProviderTokenError() from None
        if response.status_code == 401:
            # Trello also answers 401 for a board the user cannot see. Only a token
            # that cannot read its own member is revoked or expired.
            if path.startswith(("/members/me", "/tokens/")):
                raise ConnectionRevoked()
            self._get(token, "/members/me", {"fields": "id"})
            raise TrelloNotFound()
        if response.status_code in {400, 404}:
            raise TrelloNotFound()
        raise ProviderTokenError()

    def _auth(self, token: str) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "Authorization": f'OAuth oauth_consumer_key="{self.app_key}", oauth_token="{token}"',
        }


def _named(items: object) -> list[dict[str, str]]:
    if not isinstance(items, list):
        raise ProviderTokenError()
    return [
        {"id": item["id"], "name": item["name"]}
        for item in items
        if isinstance(item, dict)
        and isinstance(item.get("id"), str)
        and isinstance(item.get("name"), str)
    ]


def _expiry(value: object) -> datetime | None:
    if value is None:
        return None
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        raise ProviderTokenError() from None
