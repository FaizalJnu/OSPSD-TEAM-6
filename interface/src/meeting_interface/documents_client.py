"""Reads a stored document, such as a meeting agenda, through the API's /v1/documents."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

import httpx2 as httpx

from meeting_interface.api_client import API_UNREACHABLE, BAD_RESPONSE


class DocumentsError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass(frozen=True)
class SavedAgenda:
    path: str
    title: str
    start: str
    end: str

    @property
    def offset(self) -> str:
        try:
            moment = datetime.fromisoformat(self.start)
        except ValueError:
            return ""
        return moment.isoformat()[-6:] if moment.utcoffset() is not None else ""


@dataclass(frozen=True)
class AgendaPage:
    agendas: list[SavedAgenda]
    next_offset: int | None = None


class DocumentsClient(Protocol):
    def read(self, token: str, path: str) -> str: ...

    def agendas(self, token: str, offset: int = 0) -> AgendaPage: ...


class HttpDocumentsClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    @classmethod
    def for_url(cls, base_url: str, timeout_seconds: float = 30.0) -> "HttpDocumentsClient":
        return cls(httpx.Client(base_url=base_url, timeout=timeout_seconds))

    def read(self, token: str, path: str) -> str:
        try:
            response = self._http.get(
                "/v1/documents",
                params={"path": path},
                headers={"Authorization": f"Bearer {token}"},
            )
        except httpx.HTTPError as error:
            raise DocumentsError(API_UNREACHABLE, "the service could not be reached") from error
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not isinstance(payload, dict):
            raise DocumentsError(BAD_RESPONSE, f"unexpected reply ({response.status_code})")
        content = payload.get("content")
        if response.is_success and isinstance(content, str):
            return content
        problem = payload.get("error")
        if isinstance(problem, dict) and "code" in problem:
            raise DocumentsError(str(problem["code"]), str(problem.get("message", "")))
        raise DocumentsError(BAD_RESPONSE, f"unexpected reply ({response.status_code})")

    def agendas(self, token: str, offset: int = 0) -> AgendaPage:
        try:
            response = self._http.get(
                "/v1/documents/agendas",
                params={"offset": offset},
                headers={"Authorization": f"Bearer {token}"},
            )
        except httpx.HTTPError as error:
            raise DocumentsError(API_UNREACHABLE, "the service could not be reached") from error
        try:
            body = response.json()
            if not response.is_success:
                problem = body.get("error", {})
                raise DocumentsError(str(problem["code"]), str(problem.get("message", "")))
            items = body["agendas"]
            following = body["next_offset"]
            if not isinstance(items, list) or (
                following is not None and (type(following) is not int or following <= offset)
            ):
                raise ValueError("bad page")
            agendas = []
            for item in items:
                fields = [item[key] for key in ("path", "title", "start", "end")]
                if not all(isinstance(value, str) for value in fields):
                    raise ValueError("bad agenda")
                agendas.append(SavedAgenda(*fields))
            return AgendaPage(agendas, following)
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            raise DocumentsError(BAD_RESPONSE, "the service sent an unexpected reply") from error
