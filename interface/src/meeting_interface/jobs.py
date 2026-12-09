"""Background agent jobs: submit a request, follow it, and approve what it proposes.

The agent service runs a job without the page open (product/README.md, Background
jobs). These routes submit a job with an Idempotency-Key, list and show jobs, and
cancel them. A job that ends with a proposal shows the same proposal card and
Approve button as the chat; approving goes through the same routes and checks.
"""

import re
import secrets
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from meeting_interface.agent_client import AgentClient, AgentError
from meeting_interface.agent_models import Job, OutcomeStatus, Proposal
from meeting_interface.chat import remember_conversation
from meeting_interface.messages import job_failure_text, job_help, job_status_label
from meeting_interface.session import WebSettings, session_token
from meeting_interface.time_zones import DEFAULT_TIME_ZONE, TIME_ZONES

# The agent service accepts 1 to 64 printable ASCII characters as an Idempotency-Key.
IDEMPOTENCY_KEY = re.compile(r"[!-~]{1,64}")
JOB_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
JOBS_SHOWN = 20
# How often the page asks again while a job is queued or running.
LIST_REFRESH_SECONDS = 5
JOB_REFRESH_SECONDS = 3


def new_idempotency_key() -> str:
    """A fresh key for one submit. The form carries it, so a double submit is one job."""
    return secrets.token_urlsafe(24)


# The look of each state's pill: wait (three dots), run (moving bar), ready, done, fail,
# unsure or plain.
JOB_PILLS = {
    "queued": "wait",
    "running": "run",
    "proposed": "ready",
    "succeeded": "done",
    "failed": "fail",
    "uncertain": "unsure",
}


def job_pill(state: str) -> str:
    return JOB_PILLS.get(state, "plain")


def job_state(job: Job, proposal: Proposal | None = None) -> str:
    """What a job's label and pill show: its own status until its proposal is decided.

    A proposed job then follows its proposal (#227): approved, rejected or superseded,
    and once executed, how its outcomes went (succeeded, failed or uncertain). The
    job's own copy of the proposal status is read fresh by the agent service, but only
    ``proposal``, the full proposal, has the outcomes. An executed proposal without
    them is just "executed", never shown as done.
    """
    if job.status != "proposed" or job.proposal is None:
        return job.status
    if proposal is None or proposal.id != job.proposal.id:
        status, proposal = job.proposal.status, None
    else:
        status = proposal.status
    if status == "pending":
        return "proposed"
    if status == "executed" and proposal is not None:
        return executed_state(proposal)
    return status


def executed_state(proposal: Proposal) -> str:
    """Succeeded only if every outcome did. One not reported counts as uncertain."""
    found = {outcome.status for outcome in proposal.outcomes}
    if not found or OutcomeStatus.UNCERTAIN in found:
        return OutcomeStatus.UNCERTAIN.value
    if OutcomeStatus.FAILED in found:
        return OutcomeStatus.FAILED.value
    return OutcomeStatus.SUCCEEDED.value


def executed_proposals(agent_as_user: AgentClient, jobs: list[Job]) -> dict[str, Proposal]:
    """The full proposal of each listed job whose proposal ran, by job ID, for its outcomes.

    One that cannot be read is left out, so its job shows "Approved and run".
    """
    found: dict[str, Proposal] = {}
    for job in jobs:
        if job.status == "proposed" and job.proposal and job.proposal.status == "executed":
            try:
                found[job.id] = agent_as_user.get_proposal(job.proposal.id)
            except AgentError:
                continue
    return found


def submit_job(agent_as_user: AgentClient, text: str, time_zone: str, idempotency_key: str) -> Job:
    """Queue a job the way the Jobs page does: a bad key is replaced, an unknown zone falls back."""
    if not IDEMPOTENCY_KEY.fullmatch(idempotency_key):
        idempotency_key = new_idempotency_key()
    zone = time_zone if time_zone in TIME_ZONES else DEFAULT_TIME_ZONE
    return agent_as_user.submit_job(text, zone, idempotency_key)


def local_time(moment: str | None, time_zone: str) -> str:
    """'Fri 27 Nov 2026, 15:00 (America/New_York)', in the job's time zone."""
    if moment is None:
        return ""
    try:
        when = datetime.fromisoformat(moment)
        zone = ZoneInfo(time_zone)
    except (ValueError, ZoneInfoNotFoundError):
        return moment
    return f"{when.astimezone(zone):%a %d %b %Y, %H:%M} ({time_zone})"


def add_job_routes(
    app: FastAPI, templates: Jinja2Templates, agent: AgentClient, web: WebSettings
) -> None:
    templates.env.globals.update(
        job_status_label=job_status_label,
        job_failure_text=job_failure_text,
        job_pill=job_pill,
        job_state=job_state,
        local_time=local_time,
    )
    secure = (web.public_origin or "").startswith("https://")

    def page(request: Request, name: str, **context: object) -> HTMLResponse:
        return templates.TemplateResponse(request, name, context)

    def jobs_list(token: str) -> dict[str, object]:
        """The list's context: the jobs, or what went wrong reading them."""
        agent_as_user = agent.as_user(token)
        try:
            jobs = agent_as_user.list_jobs(JOBS_SHOWN).jobs
        except AgentError as error:
            return {"jobs": [], "list_error": error, "list_help": job_help(error.code)}
        return {
            "jobs": jobs,
            "proposals": executed_proposals(agent_as_user, jobs),
            "refresh": any(job.active for job in jobs),
            "refresh_seconds": LIST_REFRESH_SECONDS,
        }

    def job_context(token: str, job: Job) -> dict[str, object]:
        """A job and, when it ended with a proposal, that proposal in full."""
        context: dict[str, object] = {
            "job": job,
            "proposal": None,
            "refresh_seconds": JOB_REFRESH_SECONDS,
        }
        if job.proposal is not None:
            try:
                proposal: Proposal = agent.as_user(token).get_proposal(job.proposal.id)
                context["proposal"] = proposal
            except AgentError as error:
                context["proposal_error"] = error
                context["proposal_help"] = job_help(error.code)
        return context

    @app.get("/jobs", response_class=HTMLResponse)
    def jobs(request: Request) -> HTMLResponse:
        token = session_token(request)
        context: dict[str, object] = {
            "time_zones": TIME_ZONES,
            "default_zone": DEFAULT_TIME_ZONE,
            "idempotency_key": new_idempotency_key(),
        }
        if token is not None:
            context.update(jobs_list(token))
        return page(request, "jobs.html", **context)

    @app.get("/jobs/list", response_class=HTMLResponse)
    def jobs_fragment(request: Request) -> HTMLResponse:
        token = session_token(request)
        if token is None:
            return page(request, "partials/job_signed_out.html")
        return page(request, "partials/jobs_list.html", **jobs_list(token))

    @app.post("/jobs", response_class=HTMLResponse)
    def submit(
        request: Request,
        text: Annotated[str, Form()] = "",
        time_zone: Annotated[str, Form()] = DEFAULT_TIME_ZONE,
        idempotency_key: Annotated[str, Form()] = "",
    ) -> HTMLResponse:
        token = session_token(request)
        if token is None:
            return page(request, "partials/job_signed_out.html")
        # The key that comes back is new, so the next request is a new job.
        context: dict[str, object] = {"next_key": new_idempotency_key()}
        if not text.strip():
            return page(
                request, "partials/job_submitted.html", problem="Type a request first.", **context
            )
        try:
            job = submit_job(agent.as_user(token), text, time_zone, idempotency_key)
        except AgentError as error:
            return page(
                request,
                "partials/job_submitted.html",
                error=error,
                help=job_help(error.code),
                **context,
            )
        return page(request, "partials/job_submitted.html", job=job, **context, **jobs_list(token))

    @app.get("/jobs/{job_id}", response_class=HTMLResponse)
    def job_page(request: Request, job_id: str) -> HTMLResponse:
        return show(request, job_id, "job.html")

    @app.get("/jobs/{job_id}/status", response_class=HTMLResponse)
    def job_status(request: Request, job_id: str) -> HTMLResponse:
        return show(request, job_id, "partials/job.html")

    def show(request: Request, job_id: str, name: str) -> HTMLResponse:
        token = session_token(request)
        if token is None:
            return page(request, name, signed_out=True, job_id=job_id)
        try:
            job = agent.as_user(token).get_job(_checked(job_id))
        except AgentError as error:
            return page(request, name, job_id=job_id, error=error, help=job_help(error.code))
        return page(request, name, **job_context(token, job))

    @app.post("/jobs/{job_id}/cancel", response_class=HTMLResponse)
    def cancel(request: Request, job_id: str) -> HTMLResponse:
        token = session_token(request)
        if token is None:
            return page(request, "partials/job.html", signed_out=True, job_id=job_id)
        try:
            job = agent.as_user(token).cancel_job(_checked(job_id))
        except AgentError as error:
            return page(
                request, "partials/job.html", job_id=job_id, error=error, help=job_help(error.code)
            )
        return page(request, "partials/job.html", **job_context(token, job))

    @app.post("/jobs/{job_id}/continue")
    def continue_in_chat(request: Request, job_id: str) -> Response:
        """Open the job's conversation in the chat, to answer the agent's question."""
        token = session_token(request)
        if token is None:
            return RedirectResponse("/jobs", status_code=303)
        try:
            job = agent.as_user(token).get_job(_checked(job_id))
        except AgentError:
            return RedirectResponse(f"/jobs/{job_id}", status_code=303)
        response = RedirectResponse("/chat", status_code=303)
        if job.conversation_id is not None:
            remember_conversation(response, job.conversation_id, secure=secure)
        return response


def _checked(job_id: str) -> str:
    """A job ID goes into the agent's URL only if it looks like one."""
    if not JOB_ID.fullmatch(job_id):
        raise AgentError("not_found", "no such job")
    return job_id
