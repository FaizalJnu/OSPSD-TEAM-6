"""Weekdays computed in code, never by the model (#228).

The model works out weekdays itself and often gets them wrong ("2026-12-12 (Monday)"
for a Saturday). Two safeguards:

* ``local_time`` gives a tool result's times with their weekday, in the user's time
  zone, so the model can copy the weekday instead of guessing it.
* ``correct_weekdays`` runs on every reply before the user sees it: each weekday that
  sits right next to a date is checked against that date and replaced if it is wrong.

A date is an ISO date (``2026-12-12``, with or without a time and an offset) or a
date with a month name and a year (``12 Dec 2026``, ``December 12, 2026``). The
weekday may come before it (``Monday 2026-12-12``, ``Sat, 12 Dec 2026``) or after it,
past any time and offset (``2026-12-12 15:00 -05:00 (Monday)``, ``2026-12-12,
Monday``). The weekday is the one of the calendar date as written: that is the day
the reader sees. A date without a year, or a weekday not next to a date, is left
alone; so is anything that is not a real date (``2026-13-45``).
"""

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

_FULL = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_SHORT = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
# Full names in any case; abbreviations only capitalized or upper case, so "sat" and
# "wed" as ordinary words are never read as weekdays.
_WEEKDAY = (
    r"(?:(?i:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
    r"|(?:Mon|Tues|Tue|Wed|Thurs|Thur|Thu|Fri|Sat|Sun|MON|TUE|WED|THU|FRI|SAT|SUN)\.?)"
    r"(?![\w])"
)
_MONTHS = {
    name: number
    for number, names in enumerate(
        (
            ("january", "jan"),
            ("february", "feb"),
            ("march", "mar"),
            ("april", "apr"),
            ("may",),
            ("june", "jun"),
            ("july", "jul"),
            ("august", "aug"),
            ("september", "sept", "sep"),
            ("october", "oct"),
            ("november", "nov"),
            ("december", "dec"),
        ),
        start=1,
    )
    for name in names
}
_MONTH = r"(?i:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")\.?(?![\w])"
# Models write dates with non-breaking hyphens and narrow spaces, and ranges with an
# en dash: hyphen, U+2010 to U+2013, and the minus sign U+2212.
_DASH = "[-\u2010\u2011\u2012\u2013\u2212]"
_SIGN = "[+\u2212\u2010\u2011-]"
_SPACE = r"[^\S\n]"
_ISO = rf"(?<![\w.])(?P<iy>\d{{4}}){_DASH}(?P<im>\d{{2}}){_DASH}(?P<id>\d{{2}})(?!\d)"
_DAY_MONTH = (
    rf"(?<![\w.])(?P<dd>\d{{1,2}})(?:st|nd|rd|th)?{_SPACE}+(?:of{_SPACE}+)?(?P<dm>{_MONTH})"
    rf",?{_SPACE}+(?P<dy>\d{{4}})(?!\d)"
)
_MONTH_DAY = (
    rf"(?<![\w.])(?P<mm>{_MONTH}){_SPACE}+(?P<md>\d{{1,2}})(?:st|nd|rd|th)?(?![\w])"
    rf",?{_SPACE}+(?P<my>\d{{4}})(?!\d)"
)
_CLOCK = rf"\d{{1,2}}:\d{{2}}(?::\d{{2}}(?:\.\d+)?)?(?:{_SPACE}?(?i:[ap]\.?m\.?))?"
# Zones after a time: "-05:00", "Z", "UTC-05:00", "EST", "America/New_York", each
# possibly in parentheses, up to three of them ("EST (UTC-05:00)").
_ZONE = (
    rf"(?:{_SPACE}?\(?(?:(?:UTC|GMT)?{_SPACE}?(?:Z|{_SIGN}\d{{2}}:?\d{{2}})"
    rf"|(?!(?:MON|TUE|WED|THU|FRI|SAT|SUN)\b)[A-Z]{{3,4}}|[A-Za-z]+/[A-Za-z_]+)\)?(?![\w]))"
)
_TIME = rf"{_CLOCK}{_ZONE}{{0,3}}"
# What may follow the date before a weekday written after it: a time or a time range.
_TAIL = (
    rf"(?:(?:T|{_SPACE}*,?{_SPACE}*(?:at{_SPACE}+)?){_TIME}"
    rf"(?:{_SPACE}*(?:{_DASH}|to){_SPACE}*{_TIME})?)?"
)
_DATE_WITH_WEEKDAY = re.compile(
    rf"(?:(?P<before>{_WEEKDAY}),?{_SPACE}+)?"
    rf"(?:{_ISO}|{_DAY_MONTH}|{_MONTH_DAY})"
    rf"{_TAIL}"
    rf"(?:{_SPACE}*\({_SPACE}*(?P<bracketed>{_WEEKDAY}){_SPACE}*\)"
    # "2026-12-12, Saturday", but not "2026-12-07, Tuesday 2026-12-08": that weekday
    # belongs to the next date.
    rf"|,{_SPACE}*(?P<after>{_WEEKDAY})(?!,?{_SPACE}*(?:\d|{_MONTH})))?"
)


def correct_weekdays(text: str) -> str:
    """The text with every weekday next to a date set to that date's weekday."""
    return _DATE_WITH_WEEKDAY.sub(_corrected, text)


def local_time(instant: str, time_zone: str | None = None) -> str | None:
    """'Saturday 2026-12-12 15:00 (UTC-05:00)': an ISO time in ``time_zone``, or in its
    own offset when ``time_zone`` is None. None if it is not an ISO time with an offset.
    """
    try:
        moment = datetime.fromisoformat(instant)
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    if time_zone is not None:
        moment = moment.astimezone(ZoneInfo(time_zone))
    offset = moment.strftime("%z")
    return f"{moment:%A %Y-%m-%d %H:%M} (UTC{offset[:3]}:{offset[3:]})"


def _corrected(match: re.Match[str]) -> str:
    day = _date(match)
    named = [group for group in ("before", "bracketed", "after") if match[group] is not None]
    if day is None or not named:
        return match[0]
    whole, start = match[0], match.start()
    for group in reversed(named):  # from the end, so earlier positions stay valid
        begin, end = match.start(group) - start, match.end(group) - start
        whole = whole[:begin] + _same_style(match[group], day) + whole[end:]
    return whole


def _date(match: re.Match[str]) -> date | None:
    if match["iy"] is not None:
        parts = (match["iy"], match["im"], match["id"])
    elif match["dy"] is not None:
        parts = (match["dy"], str(_month(match["dm"])), match["dd"])
    else:
        parts = (match["my"], str(_month(match["mm"])), match["md"])
    try:
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return None


def _month(name: str) -> int:
    return _MONTHS[name.rstrip(".").lower()]


def _same_style(written: str, day: date) -> str:
    """``day``'s weekday, full or short and in the case it was written in."""
    name = written.rstrip(".")
    full = name.lower() in {d.lower() for d in _FULL}
    right = (_FULL if full else _SHORT)[day.weekday()]
    if name.lower().startswith(right.lower()) and not full:
        return written  # "Tues" for a Tuesday is right as written
    if name.isupper():
        right = right.upper()
    elif name.islower():
        right = right.lower()
    return right + written[len(name) :]
