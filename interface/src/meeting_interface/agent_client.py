"""Calls to the agent service: conversations, messages, proposals, approvals, jobs.

The interface never approves or executes anything itself. It sends the agent
service the proposal hash the person saw, and the agent service and the API
check the approval. Every failure arrives as AgentError.
"""

from collections.abc import Callable
from typing import Any, Protocol

import httpx2 as httpx

from meeting_interface.agent_models import Conversation, Job, JobPage, MessageReply, Proposal
from meeting_interface.api_client import API_UNREACHABLE, BAD_RESPONSE


class AgentError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int | None = None,
        retry_after: int | None = None,
        may_have_applied: bool = False,
    ) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.status_code = status_code
        self.retry_after = retry_after
        self.may_have_applied = may_have_applied


class AgentClient(Protocol):
    def as_user(self, token: str) -> "AgentClient":
        """The same client, acting for the signed-in person whose session this is."""
        ...

    def start_conversation(self, time_zone: str) -> Conversation: ...

    def get_conversation(self, conversation_id: str) -> Conversation: ...

    def send_message(self, conversation_id: str, text: str) -> MessageReply: ...

    def get_proposal(self, proposal_id: str) -> Proposal: ...

    def approve(self, proposal_id: str, proposal_hash: str) -> Proposal: ...

    def reject(self, proposal_id: str) -> Proposal: ...

    def submit_job(self, text: str, time_zone: str, idempotency_key: str) -> Job:
        """Queue a background job; the same key and request return the same job."""
        ...

    def list_jobs(self, limit: int = 20) -> JobPage: ...

    def get_job(self, job_id: str) -> Job: ...

    def cancel_job(self, job_id: str) -> Job: ...


class HttpAgentClient:
    def __init__(self, http: httpx.Client, token: str | None = None) -> None:
        self._http = http
        self._token = token

    def as_user(self, token: str) -> "HttpAgentClient":
        return HttpAgentClient(self._http, token)

    @classmethod
    def for_url(cls, base_url: str, timeout_seconds: float = 120.0) -> "HttpAgentClient":
        return cls(httpx.Client(base_url=base_url, timeout=timeout_seconds))

    def start_conversation(self, time_zone: str) -> Conversation:
        body = {"time_zone": time_zone}
        return self._call("POST", "/v1/conversations", body, Conversation.from_json)

    def get_conversation(self, conversation_id: str) -> Conversation:
        path = f"/v1/conversations/{conversation_id}"
        return self._call("GET", path, None, Conversation.from_json)

    def send_message(self, conversation_id: str, text: str) -> MessageReply:
        path = f"/v1/conversations/{conversation_id}/messages"
        return self._call("POST", path, {"text": text}, MessageReply.from_json)

    def get_proposal(self, proposal_id: str) -> Proposal:
        return self._call("GET", f"/v1/proposals/{proposal_id}", None, Proposal.from_json)

    def approve(self, proposal_id: str, proposal_hash: str) -> Proposal:
        path = f"/v1/proposals/{proposal_id}/approve"
        return self._call("POST", path, {"proposal_hash": proposal_hash}, Proposal.from_json)

    def reject(self, proposal_id: str) -> Proposal:
        return self._call("POST", f"/v1/proposals/{proposal_id}/reject", None, Proposal.from_json)

    def submit_job(self, text: str, time_zone: str, idempotency_key: str) -> Job:
        body = {"text": text, "time_zone": time_zone}
        headers = {"Idempotency-Key": idempotency_key}
        return self._call("POST", "/v1/jobs", body, Job.from_json, headers)

    def list_jobs(self, limit: int = 20) -> JobPage:
        return self._call("GET", f"/v1/jobs?limit={limit}", None, JobPage.from_json)

    def get_job(self, job_id: str) -> Job:
        return self._call("GET", f"/v1/jobs/{job_id}", None, Job.from_json)

    def cancel_job(self, job_id: str) -> Job:
        return self._call("POST", f"/v1/jobs/{job_id}/cancel", None, Job.from_json)

    def _call[T](
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None,
        parse: Callable[[dict[str, Any]], T],
        extra_headers: dict[str, str] | None = None,
    ) -> T:
        try:
            headers = dict(extra_headers or {})
            if self._token is not None:
                headers["Authorization"] = f"Bearer {self._token}"
            response = self._http.request(method, path, json=body, headers=headers)
        except httpx.HTTPError as error:
            raise AgentError(API_UNREACHABLE, "the agent could not be reached") from error
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not isinstance(payload, dict):
            raise _bad_response(response.status_code)
        try:
            if response.is_success:
                return parse(payload)
            failure = _error_from(payload, response)
        except (KeyError, TypeError, ValueError) as broken:
            raise _bad_response(response.status_code) from broken
        raise failure


def _error_from(payload: dict[str, Any], response: httpx.Response) -> AgentError:
    error = payload.get("error")
    if not isinstance(error, dict) or "code" not in error:
        return _bad_response(response.status_code)
    retry = response.headers.get("retry-after")
    return AgentError(
        str(error["code"]),
        str(error.get("message", "")),
        status_code=response.status_code,
        retry_after=int(retry) if retry is not None and retry.isdigit() else None,
        may_have_applied=error.get("may_have_applied") is True,
    )


def _bad_response(status: int) -> AgentError:
    return AgentError(BAD_RESPONSE, f"the agent sent an unexpected reply ({status})")
