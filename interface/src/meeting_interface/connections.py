"""The Connections page: connect, reconnect and disconnect Google Calendar and Trello.

Connecting sends the browser to the provider's consent page, using the URL the API
returns. The provider sends it back to the API's callback, which stores the grant and
redirects to /connections. Every form here is checked for our own Origin, like sign-out.
"""

from collections.abc import Callable
from typing import Annotated, TypeVar

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from meeting_interface.api_client import BAD_RESPONSE
from meeting_interface.connections_client import (
    PROVIDERS,
    Connection,
    ConnectionsClient,
    ConnectionsError,
    Provider,
)
from meeting_interface.messages import connection_help
from meeting_interface.session import WebSettings, session_token

T = TypeVar("T")

LABELS = {"google_calendar": "Google Calendar", "trello": "Trello"}


def add_connection_routes(
    app: FastAPI, templates: Jinja2Templates, connections: ConnectionsClient, web: WebSettings
) -> None:
    def call(make: Callable[[], T]) -> T:
        try:
            return make()
        except (KeyError, TypeError, ValueError) as error:
            raise ConnectionsError(BAD_RESPONSE, "the service sent an unexpected reply") from error

    def page(request: Request, *, error: str | None = None, status: int = 200) -> HTMLResponse:
        token = session_token(request)
        context: dict[str, object] = {"labels": LABELS, "providers": PROVIDERS}
        if token is not None:
            try:
                found = call(lambda: connections.summaries(token))
                context["connections"] = {c.provider: c for c in found}
            except ConnectionsError as failure:
                error = error or failure.code
                context["connections"] = {}
        if error:
            context["help"] = connection_help(error)
        return templates.TemplateResponse(request, "connections.html", context, status_code=status)

    def from_this_site(request: Request) -> bool:
        return web.public_origin is not None and request.headers.get("origin") == web.public_origin

    def provider_of(name: str) -> Provider | None:
        return next((p for p in PROVIDERS if p == name), None)

    @app.get("/connections", response_class=HTMLResponse)
    def show(request: Request, error: str = "") -> HTMLResponse:
        # ?error=<code> lets a callback that fails send the person back here with a reason.
        return page(request, error=error[:64] or None)

    @app.post("/connections/{name}/connect", response_model=None)
    def connect(request: Request, name: str) -> Response:
        provider, token = provider_of(name), session_token(request)
        if provider is None:
            return HTMLResponse("Unknown provider.", status_code=404)
        if not from_this_site(request):
            return HTMLResponse("This request must come from this site.", status_code=403)
        if token is None:
            return page(request, error="unauthorized", status=401)
        try:
            url = call(lambda: connections.start(token, provider))
        except ConnectionsError as failure:
            return page(request, error=failure.code)
        return RedirectResponse(url, status_code=303)

    @app.post("/connections/{name}/disconnect", response_model=None)
    def disconnect(request: Request, name: str) -> Response:
        provider, token = provider_of(name), session_token(request)
        if provider is None:
            return HTMLResponse("Unknown provider.", status_code=404)
        if not from_this_site(request):
            return HTMLResponse("This request must come from this site.", status_code=403)
        if token is None:
            return page(request, error="unauthorized", status=401)
        try:
            call(lambda: connections.disconnect(token, provider))
        except ConnectionsError as failure:
            return page(request, error=failure.code)
        return RedirectResponse("/connections", status_code=303)

    @app.get("/connections/trello/lists", response_class=HTMLResponse)
    def trello_lists(request: Request, board_id: str = "") -> HTMLResponse:
        token = session_token(request)
        context: dict[str, object] = {"board_id": board_id, "lists": []}
        if token is None:
            context["help"] = connection_help("unauthorized")
        elif board_id:
            try:
                context["lists"] = call(lambda: connections.lists(token, board_id))
            except ConnectionsError as failure:
                context["help"] = connection_help(failure.code)
        return templates.TemplateResponse(request, "partials/trello_lists.html", context)

    @app.get("/connections/trello/boards", response_class=HTMLResponse)
    def trello_boards(request: Request) -> HTMLResponse:
        token = session_token(request)
        context: dict[str, object] = {"boards": []}
        if token is None:
            context["help"] = connection_help("unauthorized")
        else:
            try:
                context["boards"] = call(lambda: connections.boards(token))
            except ConnectionsError as failure:
                context["help"] = connection_help(failure.code)
        return templates.TemplateResponse(request, "partials/trello_boards.html", context)

    @app.post("/connections/trello/list", response_model=None)
    def choose_list(
        request: Request,
        board_id: Annotated[str, Form()] = "",
        list_id: Annotated[str, Form()] = "",
    ) -> Response:
        token = session_token(request)
        if not from_this_site(request):
            return HTMLResponse("This request must come from this site.", status_code=403)
        if token is None:
            return page(request, error="unauthorized", status=401)
        try:
            call(lambda: connections.choose_list(token, board_id, list_id))
        except ConnectionsError as failure:
            return page(request, error=failure.code)
        return RedirectResponse("/connections", status_code=303)


def needs_list(connection: Connection | None) -> bool:
    return connection is not None and not connection.settings.get("list_id")
