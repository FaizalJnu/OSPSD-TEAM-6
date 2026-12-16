"""Chat with the agent and approve or reject its proposals.

The routes collect what the person typed or chose and pass it to the agent
service. Approving sends back the proposal hash the person saw, so an approval
never covers changes they did not see; the agent service and the API check it.
"""

import re
from asyncio import sleep
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from meeting_interface.agenda_view import parse_agenda
from meeting_interface.agent_client import AgentClient, AgentError
from meeting_interface.agent_models import Conversation, MessageReply, Proposal
from meeting_interface.connections_client import ConnectionsClient, ConnectionsError
from meeting_interface.documents_client import DocumentsClient, DocumentsError
from meeting_interface.messages import RUN_REFERENCE, agent_help, stop_reason_text
from meeting_interface.models import Run
from meeting_interface.session import WebSettings, session_token
from meeting_interface.time_zones import DEFAULT_TIME_ZONE, TIME_ZONES

CHAT_COOKIE = "chat_conversation"
# The htmx event a successful send raises on the form; chat.js clears the message box.
MESSAGE_SENT = "chat-message-sent"
# Sent after an approval or rejection, so a job page reads its new label (#227).
PROPOSAL_DECIDED = "proposal-decided"
TRELLO_CARD = re.compile(r"[0-9a-f]{24}")
# Does a reply ask for approval (#215)? The same rule as the agent service's
# asks_to_approve_a_proposal, sentence by sentence: a claim that something awaits approval;
# an approve or confirm verb followed by what it applies to; or a request for leave to act
# ("Would you like me to submit this proposal?", "Shall I go ahead?"). A sentence about a
# proposal still to come ("once you confirm, I'll prepare it") and a question asking for
# details never match.
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]*")
_CLAIMS_PENDING = re.compile(
    r"\b(?:pending|awaiting|waiting for)\s+(?:your\s+)?(?:approval|confirmation)\b", re.IGNORECASE
)
_APPROVE = re.compile(r"\b(?:approv|confirm)\w*", re.IGNORECASE)
_PROPOSAL = re.compile(
    r"\b(?:it|this|that|these|them|proposal|proposed|meeting|changes|above|below)\b",
    re.IGNORECASE,
)
_ASKS_LEAVE = re.compile(
    r"\b(?:(?:shall|should|can|may) (?:I|we)|(?:like|want)(?: me)? to)\b", re.IGNORECASE
)
_GO_AHEAD = re.compile(r"\b(?:submit|proceed|go ahead)\w*", re.IGNORECASE)
_MAKE = re.compile(r"\b(?:create|book)\b", re.IGNORECASE)
_LET_ME_KNOW = re.compile(r"\b(?:let me know|tell me) if\b", re.IGNORECASE)
_LATER = re.compile(
    r"\b(?:once|after|when|before|if|I'll|I will|will (?:prepare|propose|create|make|draft))\b",
    re.IGNORECASE,
)
# A UTC offset such as -05:00, as the agent writes it in a proposal's times.
UTC_OFFSET = re.compile(r"[+-](?:[01]\d|2[0-3]):[0-5]\d")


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


def _moment(value: object) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def _zone(offset: str | None) -> timezone | None:
    if offset is None or not UTC_OFFSET.fullmatch(offset):
        return None
    sign = -1 if offset.startswith("-") else 1
    return timezone(sign * timedelta(hours=int(offset[1:3]), minutes=int(offset[4:6])))


def proposal_offset(proposal: Proposal) -> str | None:
    """The UTC offset the meeting was proposed in, such as '-05:00'.

    The API answers with the meeting's times in UTC (#219). The proposal keeps the
    offset of the person's time zone, so pages show times in it.
    """
    for action in proposal.actions:
        moment = _moment(action.arguments.get("start"))
        if moment is not None and moment.utcoffset() is not None:
            return moment.isoformat()[-6:]
    return None


def in_offset(value: object, offset: str | None) -> datetime | None:
    """The time, moved to the offset when one is given; as written otherwise."""
    moment = _moment(value)
    zone = _zone(offset)
    if moment is None or zone is None or moment.utcoffset() is None:
        return moment
    return moment.astimezone(zone)


def local_meeting_time(start: object, end: object, offset: str | None) -> str:
    """meeting_time in the person's offset: '... 16:00 to 16:30 (UTC-05:00)', not UTC."""
    begin, finish = in_offset(start, offset), in_offset(end, offset)
    if begin is None or finish is None:
        return meeting_time(start, end)
    return meeting_time(begin.isoformat(), finish.isoformat())


def calendar_day_url(
    start: str | None, offset: str | None = None, account: str | None = None
) -> str | None:
    """Google Calendar on the meeting's day, as the connected account when known (#219).

    The day is taken in the person's offset: a 20:00 New York meeting is the next day in
    UTC. Without authuser, Google opens the browser's default account, which may not be
    the one Meeting Prep wrote to.
    """
    day = in_offset(start, offset)
    if day is None:
        return None
    url = f"https://calendar.google.com/calendar/r/day/{day.year}/{day.month}/{day.day}"
    return f"{url}?{urlencode({'authuser': account})}" if account else url


def asks_for_approval(text: str | None) -> bool:
    """True if a sentence of the reply asks the person to approve something."""
    return text is not None and any(
        _CLAIMS_PENDING.search(sentence) is not None
        or _asks_approval(sentence)
        or _asks_leave_to_act(sentence)
        for sentence in _SENTENCE.findall(text)
    )


def _asks_approval(sentence: str) -> bool:
    verb = _APPROVE.search(sentence)
    return (
        verb is not None
        and _PROPOSAL.search(sentence, verb.end()) is not None
        and _LATER.search(sentence) is None
    )


def _asks_leave_to_act(sentence: str) -> bool:
    leave = _ASKS_LEAVE.search(sentence)
    if leave is None or _LATER.search(_LET_ME_KNOW.sub("", sentence)) is not None:
        return False
    if _GO_AHEAD.search(sentence, leave.end()) is not None:
        return True
    make = _MAKE.search(sentence, leave.end())
    return make is not None and _PROPOSAL.search(sentence, make.end()) is not None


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


async def send_chat_message(
    request: Request, agent: AgentClient, conversation_id: str, text: str
) -> MessageReply:
    """Retry only a shared-budget refusal before the agent accepts a message (#255).

    Keep the caller's original session and conversation. Each attempt goes
    through the agent's session, ownership, pause and budget checks again.
    """
    remaining_wait = 60
    retries_left = 4
    while True:
        try:
            return await run_in_threadpool(agent.send_message, conversation_id, text)
        except AgentError as error:
            delay = error.retry_after
            if (
                error.status_code != 429
                or error.code != "busy"
                or error.may_have_applied
                or delay is None
                or not 0 < delay <= remaining_wait
                or not retries_left
            ):
                raise
            remaining_wait -= delay
            retries_left -= 1
            await sleep(delay)
            if await request.is_disconnected():
                raise


def add_chat_routes(
    app: FastAPI,
    templates: Jinja2Templates,
    agent: AgentClient,
    web: WebSettings,
    documents: DocumentsClient | None = None,
    connections: ConnectionsClient | None = None,
) -> None:
    templates.env.globals.update(
        meeting_time=meeting_time,
        local_meeting_time=local_meeting_time,
        proposal_offset=proposal_offset,
        run_reference=RUN_REFERENCE,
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

    def calendar_account(token: str) -> str | None:
        """The Google account the person connected for Calendar, to name in links."""
        if connections is None:
            return None
        try:
            summaries = connections.summaries(token)
        except ConnectionsError:
            return None
        return next(
            (
                c.account
                for c in summaries
                if c.provider == "google_calendar" and c.status == "connected"
            ),
            None,
        )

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
    async def send(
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
            conversation_id = await run_in_threadpool(
                conversation_for, agent_as_user, conversation_id, time_zone
            )
            reply = await send_chat_message(request, agent_as_user, conversation_id, text)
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
            replaced=await run_in_threadpool(replaced_proposal, agent_as_user, reply),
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
        account = calendar_account(token) if proposal.outcomes else None
        decided = fragment(request, "proposal", proposal=proposal, calendar_account=account)
        decided.headers["HX-Trigger"] = PROPOSAL_DECIDED
        return decided

    if documents is None:
        return

    @app.get("/agendas", response_class=HTMLResponse)
    def agendas(
        request: Request, offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0
    ) -> HTMLResponse:
        token = session_token(request)
        context: dict[str, object] = {}
        if token is None:
            context["signed_out"] = True
        else:
            try:
                context["page"] = documents.agendas(token, offset)
            except DocumentsError:
                context["problem"] = True
        return templates.TemplateResponse(request, "agendas.html", context)

    @app.get("/agenda", response_class=HTMLResponse)
    def agenda(request: Request, path: str = "", offset: str = "") -> HTMLResponse:
        """The saved agenda, with times in the offset the meeting was proposed in."""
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
        parsed = parse_agenda(content) if content is not None else None
        return templates.TemplateResponse(
            request,
            "agenda.html",
            {
                "path": path,
                "content": content,
                "problem": problem,
                "agenda": parsed,
                "offset": offset if UTC_OFFSET.fullmatch(offset) else None,
                "calendar_account": calendar_account(token) if parsed else None,
            },
        )
