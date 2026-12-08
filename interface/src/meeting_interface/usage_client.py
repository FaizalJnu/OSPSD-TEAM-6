"""Usage counts across all users, from the API's /v1/usage: counts only, never a person."""

from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

import httpx2 as httpx

from meeting_interface.api_client import API_UNREACHABLE, BAD_RESPONSE


class UsageError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass(frozen=True)
class DayUsage:
    day: date
    conversations: int
    people: int


@dataclass(frozen=True)
class Usage:
    days: list[DayUsage]
    requests: int
    approved_requests: int
    approved_percent: float | None
    active_now: int
    people: int
    returning_people: int
    active_window_minutes: int = 5

    @classmethod
    def from_json(cls, body: dict[str, Any]) -> "Usage":
        percent = body.get("approved_percent")
        return cls(
            days=[
                DayUsage(
                    date.fromisoformat(str(d["day"])), int(d["conversations"]), int(d["people"])
                )
                for d in body["days"]
            ],
            requests=int(body["requests"]),
            approved_requests=int(body["approved_requests"]),
            approved_percent=None if percent is None else float(percent),
            active_now=int(body["active_now"]),
            people=int(body["people"]),
            returning_people=int(body["returning_people"]),
            active_window_minutes=int(body.get("active_window_minutes", 5)),
        )


class UsageClient(Protocol):
    def stats(self, token: str) -> Usage: ...


class HttpUsageClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    @classmethod
    def for_url(cls, base_url: str, timeout_seconds: float = 30.0) -> "HttpUsageClient":
        return cls(httpx.Client(base_url=base_url, timeout=timeout_seconds))

    def stats(self, token: str) -> Usage:
        try:
            response = self._http.get("/v1/usage", headers={"Authorization": f"Bearer {token}"})
        except httpx.HTTPError as error:
            raise UsageError(API_UNREACHABLE, "the service could not be reached") from error
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not isinstance(payload, dict):
            raise UsageError(BAD_RESPONSE, f"unexpected reply ({response.status_code})")
        if not response.is_success:
            problem = payload.get("error")
            if isinstance(problem, dict) and "code" in problem:
                raise UsageError(str(problem["code"]), str(problem.get("message", "")))
            raise UsageError(BAD_RESPONSE, f"unexpected reply ({response.status_code})")
        try:
            return Usage.from_json(payload)
        except (KeyError, TypeError, ValueError) as error:
            raise UsageError(BAD_RESPONSE, "the service sent an unexpected reply") from error
