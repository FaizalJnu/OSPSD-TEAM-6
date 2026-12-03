"""Reads a stored document, such as a meeting agenda, through the API's /v1/documents."""

from typing import Protocol

import httpx2 as httpx

from meeting_interface.api_client import API_UNREACHABLE, BAD_RESPONSE


class DocumentsError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class DocumentsClient(Protocol):
    def read(self, token: str, path: str) -> str: ...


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
