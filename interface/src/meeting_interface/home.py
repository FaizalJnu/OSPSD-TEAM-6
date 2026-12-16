"""The home page: a greeting, the connections at a glance, one ask box and today's jobs.

Asking reuses the other pages' code paths. Without "Run in the background" the
request goes to the agent as a chat message (chat.py) and the browser moves to
/chat, where the conversation and any proposal show. With it, the request is
submitted as a background job exactly as the Jobs page submits one (jobs.py),
and it appears at the top of Today's list.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from meeting_interface.agent_client import AgentClient, AgentError
from meeting_interface.agent_models import Job
from meeting_interface.chat import conversation_for, remember_conversation, send_chat_message
from meeting_interface.connections import LABELS
from meeting_interface.connections_client import Connection, ConnectionsClient, ConnectionsError
from meeting_interface.jobs import (
    JOB_ID,
    JOBS_SHOWN,
    LIST_REFRESH_SECONDS,
    executed_proposals,
    new_idempotency_key,
    submit_job,
)
from meeting_interface.messages import agent_help, job_help
from meeting_interface.session import WebSettings, session_token
from meeting_interface.time_zones import DEFAULT_TIME_ZONE, TIME_ZONES

# Today's list shows at most this many jobs; the Jobs page has the rest.
TODAY_SHOWN = 5
SUGGESTIONS = (
    "Prepare Friday's sprint review",
    "Book a retro with the open bugs",
    "What is on my calendar this week?",
)


def utc_now() -> datetime:
    """The current time. Tests replace it to pick the time of day."""
    return datetime.now(UTC)


def default_zone() -> ZoneInfo:
    """The zone that decides the greeting and what today is; UTC without time zone data."""
    try:
        return ZoneInfo(DEFAULT_TIME_ZONE)
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def greeting(moment: datetime) -> str:
    """'Good morning.' before noon, 'Good afternoon.' before 18:00, then 'Good evening.'"""
    if moment.hour < 12:
        return "Good morning."
    if moment.hour < 18:
        return "Good afternoon."
    return "Good evening."


@dataclass(frozen=True)
class Chip:
    label: str
    state: str  # ok, attention or off
    note: str = ""
    href: str | None = None


def connection_chips(found: dict[str, Connection]) -> list[Chip]:
    """One chip per provider the Connections page lists, then Storage, which is built in."""
    chips: list[Chip] = []
    for provider, label in LABELS.items():
        connection = found.get(provider)
        if connection is None:
            chips.append(Chip(label, "off", "not connected", "/connections"))
        elif connection.status != "connected":
            chips.append(Chip(label, "attention", "needs attention", "/connections"))
        elif provider == "trello":
            list_name = connection.settings.get("list_name")
            if connection.settings.get("list_id") and list_name:
                chips.append(Chip(f"Trello: {list_name}", "ok"))
            else:
                chips.append(Chip("Trello: choose a list", "ok", href="/connections"))
        else:
            chips.append(Chip(label, "ok"))
    chips.append(Chip("Storage", "ok"))
    return chips


def todays_jobs(jobs: list[Job], now: datetime, zone: ZoneInfo) -> list[Job]:
    """The jobs submitted on today's date in the zone, in the order given, at most 5."""
    today = now.astimezone(zone).date()
    found = []
    for job in jobs:
        try:
            submitted = datetime.fromisoformat(job.created_at)
        except ValueError:
            continue
        if submitted.tzinfo is not None and submitted.astimezone(zone).date() == today:
            found.append(job)
    return found[:TODAY_SHOWN]


def submitted_at(moment: str) -> str:
    """'today, 15:00', in the default time zone that decides what today is."""
    try:
        when = datetime.fromisoformat(moment).astimezone(default_zone())
    except ValueError:
        return moment
    return f"today, {when:%H:%M}"


def add_home_routes(
    app: FastAPI,
    templates: Jinja2Templates,
    agent: AgentClient,
    web: WebSettings,
    connections: ConnectionsClient | None,
) -> None:
    templates.env.globals.update(submitted_at=submitted_at)
    secure = (web.public_origin or "").startswith("https://")

    def page(request: Request, name: str, **context: object) -> HTMLResponse:
        return templates.TemplateResponse(request, name, context)

    def chips(token: str) -> list[Chip]:
        if connections is None:
            return [Chip("Storage", "ok")]
        try:
            found = connections.summaries(token)
        except (ConnectionsError, KeyError, TypeError, ValueError):
            return [Chip("Connections", "attention", "could not be read", "/connections")]
        return connection_chips({c.provider: c for c in found})

    def today(
        token: str, *, watching: frozenset[str] = frozenset(), **extra: object
    ) -> dict[str, object]:
        """Today's list: its jobs, or what went wrong reading them.

        ``watching`` holds the jobs that were waiting or running when the list was
        last shown, so one that is now ready can pop once.
        """
        agent_as_user = agent.as_user(token)
        try:
            # 20 is the daily job limit, so one page holds all of today's jobs.
            jobs = agent_as_user.list_jobs(JOBS_SHOWN).jobs
        except AgentError as error:
            return {"today": [], "today_error": error, "today_help": job_help(error.code), **extra}
        shown = todays_jobs(jobs, utc_now(), default_zone())
        active = [job.id for job in shown if job.active]
        return {
            "today": shown,
            "proposals": executed_proposals(agent_as_user, shown),
            "refresh": bool(active),
            "refresh_seconds": LIST_REFRESH_SECONDS,
            "watching": ",".join(active),
            "popped": {job.id for job in shown if job.id in watching and not job.active},
            **extra,
        }

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> HTMLResponse:
        token = session_token(request)
        context: dict[str, object] = {
            "greeting": greeting(utc_now().astimezone(default_zone())),
            "time_zones": TIME_ZONES,
            "default_zone": DEFAULT_TIME_ZONE,
            "suggestions": SUGGESTIONS,
        }
        if token is not None:
            context["chips"] = chips(token)
            context["idempotency_key"] = new_idempotency_key()
            context.update(today(token))
        return page(request, "home.html", **context)

    @app.get("/today", response_class=HTMLResponse)
    def today_fragment(request: Request, watching: str = "") -> HTMLResponse:
        token = session_token(request)
        if token is None:
            return page(request, "partials/ask_result.html", signed_out=True)
        ids = frozenset(i for i in watching.split(",")[:TODAY_SHOWN] if JOB_ID.fullmatch(i))
        return page(request, "partials/today.html", **today(token, watching=ids, refreshed=True))

    @app.post("/ask", response_model=None)
    async def ask(
        request: Request,
        text: Annotated[str, Form()] = "",
        time_zone: Annotated[str, Form()] = DEFAULT_TIME_ZONE,
        background: Annotated[str, Form()] = "",
        idempotency_key: Annotated[str, Form()] = "",
    ) -> Response:
        token = session_token(request)
        if token is None:
            return page(request, "partials/ask_result.html", signed_out=True)
        from_htmx = request.headers.get("hx-request") == "true"
        # The key that comes back is new, so the next background request is a new job.
        context: dict[str, object] = {"next_key": new_idempotency_key()}
        if not text.strip():
            return page(
                request, "partials/ask_result.html", problem="Type a request first.", **context
            )
        agent_as_user = agent.as_user(token)
        if background:
            try:
                job = await run_in_threadpool(
                    submit_job, agent_as_user, text, time_zone, idempotency_key
                )
            except AgentError as error:
                return page(
                    request,
                    "partials/ask_result.html",
                    error=error,
                    help=job_help(error.code),
                    **context,
                )
            if not from_htmx:
                return RedirectResponse("/", status_code=303)
            return page(
                request,
                "partials/ask_result.html",
                job=job,
                **context,
                **await run_in_threadpool(today, token, new_id=job.id, refreshed=True),
            )
        conversation_id = ""
        try:
            conversation_id = await run_in_threadpool(
                conversation_for, agent_as_user, "", time_zone
            )
            await send_chat_message(request, agent_as_user, conversation_id, text)
        except AgentError as error:
            failed = page(
                request,
                "partials/ask_result.html",
                error=error,
                help=agent_help(error.code),
                **context,
            )
            if conversation_id:
                remember_conversation(failed, conversation_id, secure=secure)
            return failed
        moved: Response
        if from_htmx:
            # htmx follows HX-Redirect with a full page load, so /chat shows whole.
            moved = Response(status_code=200, headers={"HX-Redirect": "/chat"})
        else:
            moved = RedirectResponse("/chat", status_code=303)
        remember_conversation(moved, conversation_id, secure=secure)
        return moved
