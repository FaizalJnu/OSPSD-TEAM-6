"""The web interface: the home page, the chat, jobs, connections, and the form by hand.

Routes only collect what the person typed, call the API and agent services, and
show what they returned. Run them with:

    uvicorn --factory meeting_interface.app:app_from_env
"""

import mimetypes
import secrets
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from meeting_interface.agenda_check import agenda_item_warning
from meeting_interface.agent_client import AgentClient, HttpAgentClient
from meeting_interface.api_client import ApiClient, ApiError, HttpApiClient
from meeting_interface.auth_client import AuthClient, HttpAuthClient
from meeting_interface.chat import add_chat_routes
from meeting_interface.config import load_settings
from meeting_interface.connections import add_connection_routes
from meeting_interface.connections_client import ConnectionsClient, HttpConnectionsClient
from meeting_interface.documents_client import DocumentsClient, HttpDocumentsClient, SavedAgenda
from meeting_interface.fake_agent import DEMO_AGENDA, DEMO_AGENDA_TEXT, FakeAgentClient
from meeting_interface.fake_api import FakeApiClient
from meeting_interface.fake_auth import FakeAuthClient
from meeting_interface.fake_connections import FakeConnectionsClient
from meeting_interface.fake_documents import FakeDocumentsClient
from meeting_interface.fake_usage import FakeUsageClient
from meeting_interface.form import DEFAULT_TIME_ZONE, TIME_ZONES, FormProblem, MeetingForm
from meeting_interface.home import add_home_routes
from meeting_interface.jobs import add_job_routes
from meeting_interface.messages import error_help, status_label, step_label
from meeting_interface.models import Step, StepStatus
from meeting_interface.reply_text import render_reply
from meeting_interface.session import WebSettings, add_session
from meeting_interface.static_files import StaticVersions
from meeting_interface.usage import add_usage_routes
from meeting_interface.usage_client import HttpUsageClient, UsageClient

__all__ = ["WebSettings", "app_from_env", "create_app"]

HERE = Path(__file__).parent
# Not every system's MIME table knows the self-hosted fonts (static/fonts).
mimetypes.add_type("font/woff2", ".woff2")
STATIC_PREFIX = "/static/"

SECURITY_HEADERS = {
    # Only our own scripts and styles run; links from providers cannot load anything.
    "Content-Security-Policy": (
        "default-src 'self'; base-uri 'self'; frame-ancestors 'none'; "
        # Connect forms redirect to the provider's consent page, which form-action checks.
        "form-action 'self' https://accounts.google.com https://trello.com"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}


def create_app(
    api: ApiClient,
    agent: AgentClient,
    auth: AuthClient,
    web: WebSettings | None = None,
    connections: ConnectionsClient | None = None,
    documents: DocumentsClient | None = None,
    usage: UsageClient | None = None,
) -> FastAPI:
    web = web or WebSettings()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    versions = StaticVersions(HERE / "static")
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.globals.update(
        step_label=step_label,
        status_label=status_label,
        sign_in_url=web.sign_in_url,
        static_url=versions.url,
        render_reply=render_reply,
        agenda_item_warning=agenda_item_warning,
    )

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.middleware("http")
    async def cache_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        path = request.url.path
        if path.startswith(STATIC_PREFIX):
            name = path.removeprefix(STATIC_PREFIX)
            version = request.query_params.get("v")
            response.headers["Cache-Control"] = versions.cache_control(name, version)
        elif response.headers.get("content-type", "").startswith("text/html"):
            # Pages are per person and name the current file versions: never reuse one.
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    add_session(app, auth, web)
    add_chat_routes(app, templates, agent, web, documents, connections)
    add_job_routes(app, templates, agent, web)
    add_home_routes(app, templates, agent, web, connections)
    if connections is not None:
        add_connection_routes(app, templates, connections, web)
    if usage is not None:
        add_usage_routes(app, templates, usage)

    @app.get("/prepare", response_class=HTMLResponse)
    def prepare(request: Request) -> HTMLResponse:
        """Prepare a review meeting by hand, without the agent."""
        return templates.TemplateResponse(
            request, "prepare.html", {"time_zones": TIME_ZONES, "default_zone": DEFAULT_TIME_ZONE}
        )

    @app.post("/runs", response_class=HTMLResponse)
    def run(
        request: Request,
        title: Annotated[str, Form()],
        day: Annotated[str, Form()],
        start_time: Annotated[str, Form()],
        end_time: Annotated[str, Form()],
        time_zone: Annotated[str, Form()],
        agenda: Annotated[str, Form()] = "",
    ) -> HTMLResponse:
        form = MeetingForm(title, day, start_time, end_time, time_zone, agenda)
        try:
            run_request = form.to_request()
        except FormProblem as problem:
            return _render(templates, request, form_problem=str(problem))
        try:
            result = api.run_review_meeting(run_request)
        except ApiError as error:
            return _render(
                templates,
                request,
                steps=_steps_after(error),
                run=error.run,
                error=error,
                help=error_help(error.code),
            )
        return _render(
            templates, request, steps=result.run.steps, run=result.run, replayed=result.replayed
        )

    return app


def _render(templates: Jinja2Templates, request: Request, **context: object) -> HTMLResponse:
    defaults: dict[str, object] = {
        "steps": [],
        "run": None,
        "replayed": False,
        "error": None,
        "help": None,
        "form_problem": None,
    }
    return templates.TemplateResponse(request, "partials/run.html", {**defaults, **context})


def _steps_after(error: ApiError) -> list[Step]:
    """The run's steps, or just the failed step when the API sent no run."""
    if error.run is not None:
        return error.run.steps
    if error.step is not None:
        return [Step(error.step, StepStatus.FAILED)]
    return []


def demo_agent() -> FakeAgentClient:
    agent = FakeAgentClient()
    agent.advance_jobs = True  # jobs move one step per read, so the page can be watched
    return agent


DEMO_EMAIL = "demo@example.com"


def app_from_env() -> FastAPI:
    settings = load_settings()
    if settings.fake_api:
        web = WebSettings(
            session_cookie="meeting_session",
            public_origin=settings.public_origin or "http://127.0.0.1:8080",
            sign_in_url="/dev/sign-in",
        )
        documents = FakeDocumentsClient()
        documents.files[DEMO_AGENDA] = DEMO_AGENDA_TEXT
        documents.saved = [
            SavedAgenda(
                DEMO_AGENDA,
                "Sprint review",
                "2026-11-27T15:00:00-05:00",
                "2026-11-27T15:30:00-05:00",
            )
        ]
        auth = FakeAuthClient()
        app = create_app(
            FakeApiClient(),
            demo_agent(),
            auth,
            web,
            FakeConnectionsClient(),
            documents,
            FakeUsageClient(),
        )

        @app.get("/dev/sign-in")
        def dev_sign_in() -> RedirectResponse:
            # FAKE_API=1 only: stands in for Google so the pages can be tried locally.
            # Like the API, each sign-in is a new session, so signing out revokes only
            # that one and signing in again works.
            token = secrets.token_urlsafe(32)  # 43 characters, like a real session token
            auth.users[token] = DEMO_EMAIL
            response = RedirectResponse("/", status_code=303)
            response.set_cookie(web.session_cookie, token, httponly=True, samesite="lax")
            return response

        return app
    web = WebSettings(session_cookie=settings.session_cookie, public_origin=settings.public_origin)
    return create_app(
        HttpApiClient.for_url(
            settings.api_base_url, settings.api_key, settings.api_timeout_seconds
        ),
        HttpAgentClient.for_url(settings.agent_base_url, settings.api_timeout_seconds),
        HttpAuthClient.for_url(settings.api_base_url),
        web,
        HttpConnectionsClient.for_url(settings.api_base_url),
        HttpDocumentsClient.for_url(settings.api_base_url),
        HttpUsageClient.for_url(settings.api_base_url),
    )
