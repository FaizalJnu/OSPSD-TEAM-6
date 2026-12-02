"""The signed-in person's provider connections, through the API's /v1/connections routes.

Google Calendar and Trello are connected with their own OAuth grants; storage needs no
connection. The interface sends the session as a Bearer token and only shows what the
API returns. It never sees a provider token.
"""

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

import httpx2 as httpx

from meeting_interface.api_client import API_UNREACHABLE, BAD_RESPONSE

type Provider = Literal["google_calendar", "trello"]
PROVIDERS: tuple[Provider, ...] = ("google_calendar", "trello")


class ConnectionsError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Connection:
    provider: str
    account: str
    status: str  # connected or needs_attention
    settings: dict[str, str] = field(default_factory=dict)
    expires_at: str | None = None

    @classmethod
    def from_json(cls, body: dict[str, Any]) -> "Connection":
        expires = body.get("expires_at")
        return cls(
            provider=str(body["provider"]),
            account=str(body["account"]),
            status=str(body["status"]),
            settings={str(k): str(v) for k, v in dict(body.get("settings") or {}).items()},
            expires_at=None if expires is None else str(expires),
        )


@dataclass(frozen=True)
class Named:
    id: str
    name: str


class ConnectionsClient(Protocol):
    def summaries(self, token: str) -> list[Connection]: ...

    def start(self, token: str, provider: Provider) -> str:
        """The provider's authorization URL to send the browser to."""
        ...

    def disconnect(self, token: str, provider: Provider) -> None: ...

    def boards(self, token: str) -> list[Named]: ...

    def lists(self, token: str, board_id: str) -> list[Named]: ...

    def choose_list(self, token: str, board_id: str, list_id: str) -> None: ...


class HttpConnectionsClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    @classmethod
    def for_url(cls, base_url: str, timeout_seconds: float = 30.0) -> "HttpConnectionsClient":
        return cls(httpx.Client(base_url=base_url, timeout=timeout_seconds))

    def summaries(self, token: str) -> list[Connection]:
        body = self._call(token, "GET", "/v1/connections")
        return [Connection.from_json(item) for item in body["connections"]]

    def start(self, token: str, provider: Provider) -> str:
        url = self._call(token, "POST", f"/v1/connections/{provider}/start")["authorization_url"]
        return str(url)

    def disconnect(self, token: str, provider: Provider) -> None:
        self._call(token, "DELETE", f"/v1/connections/{provider}")

    def boards(self, token: str) -> list[Named]:
        return _named(self._call(token, "GET", "/v1/connections/trello/boards")["boards"])

    def lists(self, token: str, board_id: str) -> list[Named]:
        body = self._call(token, "GET", f"/v1/connections/trello/boards/{board_id}/lists")
        return _named(body["lists"])

    def choose_list(self, token: str, board_id: str, list_id: str) -> None:
        body = {"board_id": board_id, "list_id": list_id}
        self._call(token, "PUT", "/v1/connections/trello/list", body)

    def _call(
        self, token: str, method: str, path: str, body: object | None = None
    ) -> dict[str, Any]:
        try:
            response = self._http.request(
                method, path, json=body, headers={"Authorization": f"Bearer {token}"}
            )
        except httpx.HTTPError as error:
            raise ConnectionsError(API_UNREACHABLE, "the service could not be reached") from error
        if response.status_code == 204:
            return {}
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not isinstance(payload, dict):
            raise _bad_response(response.status_code)
        if response.is_success:
            return payload
        problem = payload.get("error")
        if isinstance(problem, dict) and "code" in problem:
            raise ConnectionsError(str(problem["code"]), str(problem.get("message", "")))
        raise _bad_response(response.status_code)


def _named(items: object) -> list[Named]:
    if not isinstance(items, list):
        raise _bad_response(200)
    return [Named(str(item["id"]), str(item["name"])) for item in items]


def _bad_response(status: int) -> ConnectionsError:
    return ConnectionsError(BAD_RESPONSE, f"the service sent an unexpected reply ({status})")
