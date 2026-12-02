"""Connect a signed-in user's Google Calendar with a separate, one-use OAuth grant."""

import base64
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated
from urllib.parse import urlencode

import httpx2
from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, RedirectResponse, Response

from meeting_prep.api.provider_tokens import GOOGLE_TOKEN_URL, ProviderTokenError
from meeting_prep.api.sign_in import AuthError, Principal, SessionAuth, verified_google_identity
from meeting_prep.db.connection_store import Connection, ConnectionStore, Tokens
from meeting_prep.token_cipher import TokenUnreadable

CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events"
GOOGLE_CALENDAR_CALLBACK = "/v1/connections/google_calendar/callback"
_GOOGLE_AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_REVOKE = "https://oauth2.googleapis.com/revoke"
_STATE = re.compile(r"[A-Za-z0-9_-]{43}")
_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


class ConnectionRejected(Exception):
    """The account did not grant the required permissions."""


@dataclass(frozen=True)
class GoogleCalendarOAuth:
    client_id: str
    client_secret: str = field(repr=False)
    callback: str
    clock: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))

    def authorize_url(self, state: str, verifier: str, nonce: str) -> str:
        digest = sha256(verifier.encode()).digest()
        query = urlencode(
            {
                "client_id": self.client_id,
                "redirect_uri": self.callback,
                "response_type": "code",
                "scope": f"openid email {CALENDAR_SCOPE}",
                "access_type": "offline",
                "prompt": "consent select_account",
                "state": state,
                "nonce": nonce,
                "code_challenge": base64.urlsafe_b64encode(digest).decode().rstrip("="),
                "code_challenge_method": "S256",
            }
        )
        return f"{_GOOGLE_AUTHORIZE}?{query}"

    def exchange(self, code: str, verifier: str, nonce: str) -> tuple[str, Tokens]:
        try:
            response = httpx2.post(
                GOOGLE_TOKEN_URL,
                data={
                    "grant_type": "authorization_code",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.callback,
                    "code_verifier": verifier,
                    "code": code,
                },
                timeout=10,
            )
            data = response.json()
        except httpx2.HTTPError, ValueError:
            raise ProviderTokenError() from None
        if response.status_code >= 500 or response.status_code == 429 or not isinstance(data, dict):
            raise ProviderTokenError()
        if response.status_code != 200:
            raise ConnectionRejected()
        access = data.get("access_token")
        refresh = data.get("refresh_token")
        lifetime = data.get("expires_in")
        raw_id_token = data.get("id_token")
        scopes = data.get("scope")
        if (
            not isinstance(access, str)
            or not access
            or not isinstance(refresh, str)
            or not refresh
            or type(lifetime) is not int
            or not 0 < lifetime <= 86400
            or not isinstance(raw_id_token, str)
            or (
                scopes is not None
                and (not isinstance(scopes, str) or CALENDAR_SCOPE not in scopes.split())
            )
        ):
            raise ConnectionRejected()
        try:
            _, email = verified_google_identity(raw_id_token, self.client_id, nonce)
        except AuthError:
            raise ConnectionRejected() from None
        return email, Tokens(access, self.clock() + timedelta(seconds=lifetime), refresh)

    def revoke(self, connection: Connection) -> None:
        try:
            response = httpx2.post(
                _GOOGLE_REVOKE,
                data={"token": connection.refresh_token or connection.access_token},
                timeout=10,
            )
            if response.status_code == 200:
                return
            if response.status_code == 400:
                data = response.json()
                if isinstance(data, dict) and data.get("error") == "invalid_token":
                    return
        except httpx2.HTTPError, ValueError:
            raise ProviderTokenError() from None
        raise ProviderTokenError()


def connections_router(
    auth: SessionAuth, store: ConnectionStore, google: GoogleCalendarOAuth
) -> APIRouter:
    router = APIRouter(prefix="/v1/connections", tags=["connections"])
    SignedIn = Annotated[Principal, Depends(auth.require)]

    @router.get("")
    def list_connections(principal: SignedIn) -> JSONResponse:
        return JSONResponse(
            {
                "connections": [
                    {
                        **asdict(summary),
                        "connected_at": summary.connected_at.isoformat(),
                        "expires_at": summary.expires_at.isoformat()
                        if summary.expires_at
                        else None,
                    }
                    for summary in store.summaries(principal.user.id)
                ]
            },
            headers=_HEADERS,
        )

    @router.post("/google_calendar/start")
    def start_google(principal: SignedIn) -> JSONResponse:
        verifier, nonce = token_urlsafe(32), token_urlsafe(32)
        state = store.start_challenge(
            principal.user.id,
            principal.token,
            "google_calendar",
            json.dumps({"verifier": verifier, "nonce": nonce}),
            auth.clock(),
        )
        return JSONResponse(
            {"authorization_url": google.authorize_url(state, verifier, nonce)},
            headers=_HEADERS,
        )

    @router.get("/google_calendar/callback")
    def google_callback(
        principal: SignedIn,
        state: Annotated[str, Query(max_length=43)] = "",
        code: Annotated[str, Query(max_length=2048)] = "",
    ) -> Response:
        if not _STATE.fullmatch(state):
            return _error(400, "invalid_connection_state", "Start the Calendar connection again.")
        try:
            secret = store.finish_challenge(
                state, principal.user.id, principal.token, "google_calendar", auth.clock()
            )
        except TokenUnreadable:
            return _error(503, "provider_unavailable", "Calendar connection is unavailable.")
        if secret is None:
            return _error(400, "invalid_connection_state", "Start the Calendar connection again.")
        if not code:
            return _error(400, "connection_rejected", "Authorize Calendar access to connect it.")
        challenge = json.loads(secret)
        try:
            email, tokens = google.exchange(code, challenge["verifier"], challenge["nonce"])
        except ConnectionRejected:
            return _error(400, "connection_rejected", "Authorize Calendar access to connect it.")
        except ProviderTokenError:
            return _error(503, "provider_unavailable", "Calendar connection is unavailable.")
        store.save(
            principal.user.id,
            "google_calendar",
            account=email,
            scopes=(CALENDAR_SCOPE,),
            tokens=tokens,
            now=auth.clock(),
        )
        return RedirectResponse(auth.origin + "/connections", status_code=303, headers=_HEADERS)

    @router.delete("/google_calendar", status_code=204)
    def disconnect_google(principal: SignedIn) -> Response:
        try:
            store.remove(principal.user.id, "google_calendar", revoke=google.revoke)
        except ProviderTokenError:
            return _error(
                503, "provider_unavailable", "Calendar could not be disconnected. Try again."
            )
        return Response(status_code=204, headers=_HEADERS)

    return router


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": code, "message": message}}, status_code=status, headers=_HEADERS
    )
