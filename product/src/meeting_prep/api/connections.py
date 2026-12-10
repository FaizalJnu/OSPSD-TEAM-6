"""Connect a signed-in user's Google Calendar and Trello, each with a one-use grant."""

import base64
import json
import logging
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, Any
from urllib.parse import urlencode

import httpx2
from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from meeting_prep.api.provider_tokens import GOOGLE_TOKEN_URL, ProviderTokenError
from meeting_prep.api.sign_in import AuthError, Principal, SessionAuth, verified_google_identity
from meeting_prep.api.trello_oauth import TRELLO_SCOPES, TrelloNotFound, TrelloOAuth, TrelloRefused
from meeting_prep.db.connection_store import (
    Connection,
    ConnectionRevoked,
    ConnectionStore,
    ConnectionSummary,
    Tokens,
)
from meeting_prep.token_cipher import TokenUnreadable

CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events"
GOOGLE_CALENDAR_CALLBACK = "/v1/connections/google_calendar/callback"
_GOOGLE_AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_REVOKE = "https://oauth2.googleapis.com/revoke"
_STATE = re.compile(r"[A-Za-z0-9_-]{43}")
logger = logging.getLogger(__name__)
_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
# Trello's request tokens and verifiers are hex; its IDs are 24 hex characters.
_TRELLO_TOKEN = re.compile(r"[A-Za-z0-9]{16,128}")
_TRELLO_ID = r"^[0-9a-f]{24}$"


class TrelloListChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    board_id: str = Field(pattern=_TRELLO_ID)
    list_id: str = Field(pattern=_TRELLO_ID)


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
    auth: SessionAuth,
    store: ConnectionStore,
    google: GoogleCalendarOAuth,
    trello: TrelloOAuth | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/v1/connections", tags=["connections"])
    SignedIn = Annotated[Principal, Depends(auth.require)]

    @router.get("")
    def list_connections(principal: SignedIn) -> JSONResponse:
        return JSONResponse(
            {"connections": [_summary(summary) for summary in store.summaries(principal.user.id)]},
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

    if trello is not None:
        _add_trello_routes(router, SignedIn, auth, store, trello)
    return router


def _add_trello_routes(
    router: APIRouter, SignedIn: Any, auth: SessionAuth, store: ConnectionStore, trello: TrelloOAuth
) -> None:
    """Trello's routes. Statuses, shapes and errors follow Calendar's above."""

    @router.post("/trello/start")
    def start_trello(principal: SignedIn) -> JSONResponse:
        try:
            request_token, request_secret = trello.request_token()
        except ProviderTokenError, TrelloRefused:
            return _error(503, "provider_unavailable", "Trello connection is unavailable.")
        store.start_challenge(
            principal.user.id,
            principal.token,
            "trello",
            request_secret,
            auth.clock(),
            state=request_token,
        )
        return JSONResponse(
            {"authorization_url": trello.authorize_url(request_token)}, headers=_HEADERS
        )

    @router.get("/trello/callback")
    def trello_callback(
        principal: SignedIn,
        oauth_token: Annotated[str, Query(max_length=128)] = "",
        oauth_verifier: Annotated[str, Query(max_length=128)] = "",
    ) -> Response:
        if not _TRELLO_TOKEN.fullmatch(oauth_token):
            return _error(400, "invalid_connection_state", "Start the Trello connection again.")
        try:
            request_secret = store.finish_challenge(
                oauth_token, principal.user.id, principal.token, "trello", auth.clock()
            )
        except TokenUnreadable:
            return _error(503, "provider_unavailable", "Trello connection is unavailable.")
        if request_secret is None:
            return _error(400, "invalid_connection_state", "Start the Trello connection again.")
        if not _TRELLO_TOKEN.fullmatch(oauth_verifier):
            return _error(400, "connection_rejected", "Authorize Trello access to connect it.")
        try:
            token = trello.exchange(oauth_token, request_secret, oauth_verifier)
            account, tokens = trello.account(token)
        except TrelloRefused, ConnectionRevoked:
            return _error(400, "connection_rejected", "Authorize Trello access to connect it.")
        except ProviderTokenError:
            return _error(503, "provider_unavailable", "Trello connection is unavailable.")
        # Reconnecting the same Trello account keeps the chosen list.
        previous = _trello_summary(store, principal.user.id)
        try:
            replaced = store.get(principal.user.id, "trello")
        except TokenUnreadable:
            replaced = None
        store.save(
            principal.user.id,
            "trello",
            account=account,
            scopes=TRELLO_SCOPES,
            tokens=tokens,
            now=auth.clock(),
            settings=previous.settings if previous and previous.account == account else None,
        )
        if replaced is not None and replaced.access_token != token:
            # The new connection is stored; the old token is deleted at Trello after.
            try:
                trello.revoke(replaced)
            except ProviderTokenError:
                logger.warning("old Trello token could not be deleted after reconnecting")
        return RedirectResponse(auth.origin + "/connections", status_code=303, headers=_HEADERS)

    @router.get("/trello/boards")
    def trello_boards(principal: SignedIn) -> JSONResponse:
        return _with_trello(principal.user.id, lambda token: {"boards": trello.boards(token)})

    @router.get("/trello/boards/{board_id}/lists")
    def trello_lists(
        principal: SignedIn, board_id: Annotated[str, Path(pattern=_TRELLO_ID)]
    ) -> JSONResponse:
        return _with_trello(
            principal.user.id, lambda token: {"lists": trello.lists(token, board_id)}
        )

    @router.put("/trello/list")
    def choose_trello_list(principal: SignedIn, choice: TrelloListChoice) -> JSONResponse:
        user_id = principal.user.id

        def choose(token: str) -> dict[str, object]:
            lists = trello.lists(token, choice.board_id)
            chosen = next((item for item in lists if item["id"] == choice.list_id), None)
            if chosen is None:
                raise TrelloNotFound()
            settings = {
                "board_id": choice.board_id,
                "list_id": chosen["id"],
                "list_name": chosen["name"],
            }
            # The board's name too, so the person sees where new cards go (#219). A board
            # that is not among their open boards keeps the list's name alone.
            board = next((b for b in trello.boards(token) if b["id"] == choice.board_id), None)
            if board is not None:
                settings["board_name"] = board["name"]
            store.update_settings(user_id, "trello", settings, auth.clock())
            summary = _trello_summary(store, user_id)
            if summary is None:
                raise TrelloNotFound()
            return {"connection": _summary(summary)}

        return _with_trello(user_id, choose)

    @router.delete("/trello", status_code=204)
    def disconnect_trello(principal: SignedIn) -> Response:
        try:
            store.remove(principal.user.id, "trello", revoke=trello.revoke)
        except ProviderTokenError:
            return _error(
                503, "provider_unavailable", "Trello could not be disconnected. Try again."
            )
        return Response(status_code=204, headers=_HEADERS)

    def _with_trello(user_id: str, use: Callable[[str], dict[str, object]]) -> JSONResponse:
        """Call Trello with the user's own token, and translate what goes wrong."""
        now = auth.clock()
        try:
            connection = store.get(user_id, "trello")
        except TokenUnreadable:
            return _error(503, "provider_unavailable", "Trello is unavailable. Try again.")
        if connection is None:
            return _error(404, "not_connected", "Connect Trello first.")
        if connection.status != "connected" or connection.expired(now):
            store.mark_needs_attention(user_id, "trello", now)
            return _error(409, "reconnect_required", "Reconnect Trello to continue.")
        try:
            return JSONResponse(use(connection.access_token), headers=_HEADERS)
        except ConnectionRevoked:
            # Trello answered 401: the token was revoked or has expired.
            store.mark_needs_attention(user_id, "trello", auth.clock())
            return _error(409, "reconnect_required", "Reconnect Trello to continue.")
        except TrelloNotFound:
            return _error(404, "not_found", "Choose a board and list from your Trello.")
        except ProviderTokenError:
            return _error(503, "provider_unavailable", "Trello is unavailable. Try again.")


def _trello_summary(store: ConnectionStore, user_id: str) -> ConnectionSummary | None:
    return next((s for s in store.summaries(user_id) if s.provider == "trello"), None)


def _summary(summary: ConnectionSummary) -> dict[str, object]:
    return {
        **asdict(summary),
        "connected_at": summary.connected_at.isoformat(),
        "expires_at": summary.expires_at.isoformat() if summary.expires_at else None,
    }


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": code, "message": message}}, status_code=status, headers=_HEADERS
    )
