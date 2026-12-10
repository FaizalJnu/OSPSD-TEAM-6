"""The saved agenda, read back into its parts for the agenda page (#219).

The API service writes every agenda in one fixed shape (product/src/meeting_prep/agenda.py),
with times in UTC and the card and event as raw IDs:

    # Review: <title>

    - When: <start> to <end>
    - Calendar event: <event ID>
    - Tracker issue: <card ID>
    - Run: <run ID>

    ## Agenda

    1. <item>

The document itself does not change: a resumed run must write exactly the same bytes.
The page reads it into these parts instead, to show local times and named links. A
document in any other shape gives None, and the page shows it formatted as it is.
"""

import re
from dataclasses import dataclass, field

_TITLE = re.compile(r"# Review: (?P<value>.+)")
_FIELD = re.compile(r"- (?P<name>When|Calendar event|Tracker issue|Run): (?P<value>.+)")
_WHEN = re.compile(r"(?P<start>\S+) to (?P<end>\S+)")
_ITEM = re.compile(r"\d+\. (?P<value>.+)")
_NO_ITEMS = "No agenda items."


@dataclass(frozen=True)
class Agenda:
    title: str
    start: str
    end: str
    event_id: str
    issue_id: str
    run_id: str
    items: list[str] = field(default_factory=list)


def parse_agenda(content: str) -> Agenda | None:
    """The agenda's parts, or None for a document not in the API's shape."""
    lines = [line.rstrip() for line in content.splitlines()]
    try:
        title = _TITLE.fullmatch(lines[0])
        heading = lines.index("## Agenda")
    except (IndexError, ValueError):
        return None
    if title is None:
        return None
    fields: dict[str, str] = {}
    for line in lines[1:heading]:
        if not line:
            continue
        match = _FIELD.fullmatch(line)
        if match is None:
            return None
        fields[match["name"]] = match["value"]
    when = _WHEN.fullmatch(fields.get("When", ""))
    if when is None or set(fields) != {"When", "Calendar event", "Tracker issue", "Run"}:
        return None
    items: list[str] = []
    for line in lines[heading + 1 :]:
        if not line or line == _NO_ITEMS:
            continue
        item = _ITEM.fullmatch(line)
        if item is None:
            return None
        items.append(item["value"])
    return Agenda(
        title=title["value"],
        start=when["start"],
        end=when["end"],
        event_id=fields["Calendar event"],
        issue_id=fields["Tracker issue"],
        run_id=fields["Run"],
        items=items,
    )
