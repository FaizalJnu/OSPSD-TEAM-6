"""Chat with the agent and approve or reject its proposals.

The routes collect what the person typed or chose and pass it to the agent
service. Approving sends back the proposal hash the person saw, so an approval
never covers changes they did not see; the agent service and the API check it.
"""

import re
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Any

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from meeting_interface.agent_client import AgentClient, AgentError
from meeting_interface.agent_models import Conversation, MessageReply, Proposal
from meeting_interface.documents_client import DocumentsClient, DocumentsError
from meeting_interface.form import DEFAULT_TIME_ZONE, TIME_ZONES
from meeting_interface.messages import agent_help, stop_reason_text
from meeting_interface.models import Run
from meeting_interface.session import WebSettings, session_token

CHAT_COOKIE = "chat_conversation"
# The htmx event a successful send raises on the form; chat.js clears the message box.
MESSAGE_SENT = "chat-message-sent"
TRELLO_CARD = re.compile(r"[0-9a-f]{24}")
ASKS_FOR_APPROVAL = re.compile(r"\bapprov", re.IGNORECASE)


def meeting_time(start: object, end: object) -> str:
    """'Fri 27 Nov 2026, 15:00 to 15:30 (UTC-05:00)', in the offset the agent proposed."""
    try:
        begin = datetime.fromisoformat(str(start))
        finish = datetime.fromisoformat(str(end))
    except ValueError:
        return f"{start} to {end}"
    offset = begin.strftime("%z")
    zone = f"UTC{offset[:3]}:{offset[3:]}" if offset else "no time zone"
    day = begin.strftime("%a %d %b %Y")
    if finish.date() != begin.date():
        return f"{day}, {begin:%H:%M} to {finish:%a %d %b} {finish:%H:%M} ({zone})"
    return f"{day}, {begin:%H:%M} to {finish:%H:%M} ({zone})"


def run_of(detail: dict[str, Any]) -> Run | None:
    try:
        return Run.from_json(detail)
    except (KeyError, TypeError, ValueError):
        return None


def card_url(issue_id: str | None) -> str | None:
    if issue_id is None or not TRELLO_CARD.fullmatch(issue_id):
        return None
    return f"https://trello.com/c/{issue_id}"


def calendar_day_url(start: str | None) -> str | None:
    try:
        day = datetime.fromisoformat(str(start))
    except ValueError:
        return None
    return f"https://calendar.google.com/calendar/r/day/{day.year}/{day.month}/{day.day}"


def asks_for_approval(text: str | None) -> bool:
    return text is not None and ASKS_FOR_APPROVAL.search(text) is not None


def replaced_proposal(agent_as_user: AgentClient, reply: MessageReply) -> Proposal | None:
    """The proposal the new one replaced, as the agent service now has it (#217).

    Its card is still on the page with Approve and Reject. The exchange redraws it in
    place from this, so the page shows it as replaced. If it cannot be read, the card
    stays as it was; approving it is still refused as superseded.
    """
    new = reply.proposal
    if new is None or new.supersedes is None or new.supersedes == new.id:
        return None
    try:
        return agent_as_user.get_proposal(new.supersedes)
    except AgentError:
        return None


def remember_conversation(response: Response, conversation_id: str, *, secure: bool) -> None:
    """Tell the browser which conversation /chat shows next."""
    response.set_cookie(
        CHAT_COOKIE,
        conversation_id,
        path="/chat",
        httponly=True,
        samesite="lax",
        secure=secure,
    )


def conversation_for(agent_as_user: AgentClient, conversation_id: str, time_zone: str) -> str:
    """The conversation to send to: the given one, or a new one in the time zone."""
    if conversation_id:
        return conversation_id
    zone = time_zone if time_zone in TIME_ZONES else DEFAULT_TIME_ZONE
    return agent_as_user.start_conversation(zone).id


def add_chat_routes(
    app: FastAPI,
    templates: Jinja2Templates,
    agent: AgentClient,
    web: WebSettings,
    documents: DocumentsClient | None = None,
) -> None:
    templates.env.globals.update(
        meeting_time=meeting_time,
        stop_reason_text=stop_reason_text,
        run_of=run_of,
        card_url=card_url,
        calendar_day_url=calendar_day_url,
        asks_for_approval=asks_for_approval,
    )
    secure = (web.public_origin or "").startswith("https://")

    def forget(response: Response) -> None:
        response.delete_cookie(CHAT_COOKIE, path="/chat", httponly=True, samesite="lax")

    def fragment(request: Request, name: str, **context: object) -> HTMLResponse:
        return templates.TemplateResponse(request, f"partials/{name}.html", context)

    @app.get("/chat", response_class=HTMLResponse)
    def chat(request: Request) -> HTMLResponse:
        token = session_token(request)
        saved = request.cookies.get(CHAT_COOKIE, "")
        conversation: Conversation | None = None
        if token is not None and saved:
            try:
                conversation = agent.as_user(token).get_conversation(saved)
            except AgentError:
                conversation = None
        response = templates.TemplateResponse(
            request,
            "chat.html",
            {
                "time_zones": TIME_ZONES,
                "default_zone": conversation.time_zone if conversation else DEFAULT_TIME_ZONE,
                "conversation": conversation,
            },
        )
        if saved and conversation is None:
            forget(response)
        return response

    @app.post("/chat/new")
    def new_conversation() -> RedirectResponse:
        response = RedirectResponse("/chat", status_code=303)
        forget(response)
        return response

    @app.post("/chat/messages", response_class=HTMLResponse)
    def send(
        request: Request,
        text: Annotated[str, Form()] = "",
        conversation_id: Annotated[str, Form()] = "",
        time_zone: Annotated[str, Form()] = DEFAULT_TIME_ZONE,
    ) -> HTMLResponse:
        token = session_token(request)
        if token is None:
            return fragment(request, "exchange", signed_out=True)
        if not text.strip():
            return fragment(request, "exchange", problem="Type a message first.")
        agent_as_user = agent.as_user(token)
        try:
            conversation_id = conversation_for(agent_as_user, conversation_id, time_zone)
            reply = agent_as_user.send_message(conversation_id, text)
        except AgentError as error:
            return fragment(
                request,
                "exchange",
                text=text,
                conversation_id=conversation_id,
                error=error,
                help=agent_help(error.code),
            )
        response = fragment(
            request,
            "exchange",
            text=text,
            conversation_id=conversation_id,
            reply=reply,
            replaced=replaced_proposal(agent_as_user, reply),
        )
        remember_conversation(response, conversation_id, secure=secure)
        # The agent has the message, so chat.js clears the box. After an error it stays,
        # so the person can send it again.
        response.headers["HX-Trigger"] = MESSAGE_SENT
        return response

    @app.post("/proposals/{proposal_id}/approve", response_class=HTMLResponse)
    def approve(
        request: Request, proposal_id: str, proposal_hash: Annotated[str, Form()]
    ) -> HTMLResponse:
        return decide(
            request, proposal_id, proposal_hash, lambda a: a.approve(proposal_id, proposal_hash)
        )

    @app.post("/proposals/{proposal_id}/reject", response_class=HTMLResponse)
    def reject(request: Request, proposal_id: str) -> HTMLResponse:
        return decide(request, proposal_id, "", lambda a: a.reject(proposal_id))

    def decide(
        request: Request,
        proposal_id: str,
        proposal_hash: str,
        call: Callable[[AgentClient], Proposal],
    ) -> HTMLResponse:
        token = session_token(request)
        if token is None:
            return fragment(request, "exchange", signed_out=True)
        try:
            proposal = call(agent.as_user(token))
        except AgentError as error:
            return fragment(
                request,
                "decision",
                proposal_id=proposal_id,
                proposal_hash=proposal_hash,
                error=error,
                help=agent_help(error.code),
            )
        return fragment(request, "proposal", proposal=proposal)

    if documents is None:
        return

    @app.get("/agenda", response_class=HTMLResponse)
    def agenda(request: Request, path: str = "") -> HTMLResponse:
        token = session_token(request)
        if token is None:
            return templates.TemplateResponse(
                request, "agenda.html", {"path": path, "signed_out": True}, status_code=401
            )
        try:
            content: str | None = documents.read(token, path)
            problem = None
        except DocumentsError as error:
            content, problem = None, error
        return templates.TemplateResponse(
            request, "agenda.html", {"path": path, "content": content, "problem": problem}
        )
