"""The usage page: conversations per day, requests that ended in an approved change, and
how many people are using Meeting Prep right now. Counts only, for any signed-in person.
"""

from dataclasses import dataclass

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from meeting_interface.messages import connection_help
from meeting_interface.session import session_token
from meeting_interface.usage_client import DayUsage, Usage, UsageClient, UsageError

WIDTH, HEIGHT, LEFT, BOTTOM, TOP = 700, 220, 32, 24, 12
GAP = 2


@dataclass(frozen=True)
class Bar:
    x: float
    y: float
    width: float
    height: float
    slot_x: float
    slot_width: float
    label: str
    title: str
    show_label: bool
    label_x: float
    anchor: str


def day_label(day: DayUsage) -> str:
    return f"{day.day:%a} {day.day.day} {day.day:%b}"


def bars(usage: Usage) -> tuple[list[Bar], int]:
    days = usage.days
    top = max([d.conversations for d in days] + [1])
    plot = HEIGHT - BOTTOM - TOP
    slot = (WIDTH - LEFT) / max(len(days), 1)
    drawn = []
    for i, d in enumerate(days):
        height = plot * d.conversations / top
        title = f"{day_label(d)}: {d.conversations} conversations, {d.people} people"
        drawn.append(
            Bar(
                x=LEFT + i * slot + GAP,
                y=TOP + plot - height,
                width=slot - 2 * GAP,
                height=height,
                slot_x=LEFT + i * slot,
                slot_width=slot,
                label=day_label(d),
                title=title,
                show_label=i in (0, len(days) // 2, len(days) - 1),
                label_x=_label_x(i, len(days), LEFT + i * slot, slot),
                anchor="start" if i == 0 else "end" if i == len(days) - 1 else "middle",
            )
        )
    return drawn, top


def _label_x(index: int, count: int, slot_x: float, slot: float) -> float:
    if index == 0:
        return slot_x
    if index == count - 1:
        return slot_x + slot
    return slot_x + slot / 2


def add_usage_routes(app: FastAPI, templates: Jinja2Templates, usage: UsageClient) -> None:
    def read(request: Request) -> dict[str, object]:
        token = session_token(request)
        if token is None:
            return {"signed_out": True}
        try:
            stats = usage.stats(token)
        except UsageError as error:
            return {"help": connection_help(error.code)}
        drawn, top = bars(stats)
        return {
            "usage": stats,
            "bars": drawn,
            "top": top,
            "chart": {"width": WIDTH, "height": HEIGHT, "left": LEFT, "bottom": BOTTOM, "top": TOP},
        }

    @app.get("/usage", response_class=HTMLResponse)
    def page(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(request, "usage.html", read(request))

    @app.get("/usage/live", response_class=HTMLResponse)
    def live(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(request, "partials/usage_live.html", read(request))
