"""Builds the public status page from the uptime monitor's checks on production.

Reads the checks through the monitor's public, read-only Grafana, works out the share
that succeeded over the last 30 days and for each day, and writes one HTML file:

    uv run python scripts/build_status_page.py --out ../_site/index.html

The target, the launch-week incidents and the rest of the text are in status_page.html.
If the monitor can't be read, the page is still written and says so, so an old figure
never looks current. Uses only the standard library, so the workflow
(.github/workflows/status-page.yml) runs it without installing the project.
"""

import argparse
import http.client
import json
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from string import Template
from zoneinfo import ZoneInfo

MONITOR = "https://dsm-status.packapunch.xyz"
# The same series as the dashboard's "Production /health" panel: 1 for a check that
# succeeded, 0 for one that failed, and no sample when the check did not run.
CHECKS = 'probe_success{job="health",env="prod"}'
TARGET_PERCENT = 99
WINDOW = timedelta(days=30)  # also how long Prometheus keeps the checks
CHECK_SECONDS = 30  # scrape_interval in deploy/monitoring/prometheus/prometheus.yml
EASTERN = ZoneInfo("America/New_York")
TEMPLATE = Path(__file__).with_name("status_page.html")

# Asks Prometheus one question: the API path and its parameters in, the result out.
type Ask = Callable[[str, dict[str, str]], list[dict[str, object]]]


class MonitorError(Exception):
    """The monitor did not answer, or its answer is not in the expected form."""


@dataclass(frozen=True)
class Tally:
    checks: int
    passed: int

    @property
    def failed(self) -> int:
        return self.checks - self.passed

    @property
    def met(self) -> bool:
        return self.passed * 100 >= self.checks * TARGET_PERCENT

    @property
    def percent(self) -> str:
        """Two decimals, rounded down, so a miss never reads as 99.00 or 100.00."""
        hundredths = self.passed * 10_000 // self.checks
        return f"{hundredths // 100}.{hundredths % 100:02d}%"


@dataclass(frozen=True)
class Reading:
    up: bool | None  # the latest check; None when no check ran in the last 5 minutes
    total: Tally
    days: dict[date, Tally]  # by Eastern date, oldest first


def grafana(base_url: str, attempts: int = 3, pause: float = 5) -> Ask:
    def ask(path: str, params: dict[str, str]) -> list[dict[str, object]]:
        url = (
            f"{base_url}/api/datasources/proxy/uid/prometheus/api/v1/{path}"
            f"?{urllib.parse.urlencode(params)}"
        )
        for attempt in range(1, attempts + 1):
            try:
                # base_url is our own monitor, or an address the operator typed.
                # nosemgrep: dynamic-urllib-use-detected
                with urllib.request.urlopen(url, timeout=20) as response:
                    body = json.load(response)
                break
            # URLError and TimeoutError are OSErrors; a page that isn't JSON is a ValueError.
            except (OSError, ValueError, http.client.HTTPException) as error:
                if attempt == attempts:
                    raise MonitorError(f"{type(error).__name__}: {error}") from error
                time.sleep(pause)
        try:
            result: list[dict[str, object]] = body["data"]["result"]
        except (KeyError, TypeError) as error:
            raise MonitorError("the answer has no result") from error
        return result

    return ask


def hourly(ask: Ask, function: str, now: datetime) -> dict[int, int]:
    """One number for each hour with checks, keyed by the hour's end as a Unix time."""
    this_hour = now.replace(minute=0, second=0, microsecond=0)
    result = ask(
        "query_range",
        {
            "query": f"sum({function}({CHECKS}[1h]))",
            "start": str(int((this_hour - WINDOW).timestamp())),
            "end": str(int((this_hour + timedelta(hours=1)).timestamp())),
            "step": "3600",
        },
    )
    if not result:
        return {}
    try:
        values: list[tuple[float, str]] = result[0]["values"]  # type: ignore[assignment]
        return {int(at): int(float(value)) for at, value in values}
    except (KeyError, TypeError, ValueError) as error:
        raise MonitorError("the hourly values are not in the expected form") from error


def read(ask: Ask, now: datetime) -> Reading:
    checks = hourly(ask, "count_over_time", now)
    passed = hourly(ask, "sum_over_time", now)
    if not checks or checks.keys() != passed.keys():
        raise MonitorError("the monitor has no checks for this period")
    days: dict[date, Tally] = {}
    for end, count in sorted(checks.items()):
        day = datetime.fromtimestamp(end - 3600, EASTERN).date()
        so_far = days.get(day, Tally(0, 0))
        days[day] = Tally(so_far.checks + count, so_far.passed + passed[end])
    latest = ask("query", {"query": CHECKS, "time": str(int(now.timestamp()))})
    try:
        up = latest[0]["value"][1] == "1" if latest else None  # type: ignore[index]
    except (KeyError, TypeError, IndexError) as error:
        raise MonitorError("the latest check is not in the expected form") from error
    return Reading(up, Tally(sum(checks.values()), sum(passed.values())), days)


def day_name(day: date) -> str:
    return f"{day:%B} {day.day}"


def moment(at: datetime) -> str:
    local = at.astimezone(EASTERN)
    clock = f"{local:%I:%M} {'am' if local.hour < 12 else 'pm'}".removeprefix("0")
    return f"{day_name(local.date())}, {local.year}, {clock} Eastern"


def duration(failed: int) -> str:
    seconds = failed * CHECK_SECONDS
    if seconds < 90:
        return f"about {seconds} seconds"
    minutes = round(seconds / 60)
    return f"about {minutes} minutes" if minutes < 120 else f"about {round(minutes / 60)} hours"


def failures(tally: Tally) -> str:
    if not tally.failed:
        return "None failed"
    return f"{tally.failed:,} failed, {duration(tally.failed)} in total"


def uptime_html(reading: Reading) -> str:
    total, days = reading.total, list(reading.days.items())
    rows = "\n".join(
        f'<tr><th scope="row">{day_name(day)}</th><td>{tally.checks:,}</td>'
        f"<td>{tally.failed:,}</td><td>{tally.percent}</td></tr>"
        for day, tally in reversed(days)
    )
    verdict = "Target met" if total.met else "Target not met"
    return f"""\
<p class="figure"><strong>{total.percent}</strong>
<span class="{"ok" if total.met else "bad"}">{verdict}</span></p>
<p>of checks on production succeeded from {day_name(days[0][0])} to {day_name(days[-1][0])}.
{total.checks:,} checks ran. {failures(total)}.</p>
<table>
<thead><tr><th scope="col">Day (Eastern)</th><th scope="col">Checks</th>
<th scope="col">Failed</th><th scope="col">Succeeded</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<p class="note">A full day has 2,880 checks. Fewer on a past day means the monitor itself
was off for part of it. We don't count that time as up or down.</p>"""


NO_READING = f"""\
<p>We could not read the monitor at this update, so there is no current figure.
Try the <a href="{MONITOR}">live dashboard</a>.</p>"""


def render(reading: Reading | None, now: datetime) -> str:
    if reading is None or reading.up is None:
        state, word = "unknown", "We don't know if production is up"
    elif reading.up:
        state, word = "ok", "Production is up"
    else:
        state, word = "bad", "Production is down"
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        state=state,
        word=word,
        updated=moment(now),
        target=TARGET_PERCENT,
        uptime=uptime_html(reading) if reading else NO_READING,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the public status page.")
    parser.add_argument("--out", type=Path, required=True, help="the HTML file to write")
    parser.add_argument("--monitor", default=MONITOR, help="the Grafana address to read")
    args = parser.parse_args(argv)
    now = datetime.now(UTC)
    reading = None
    try:
        reading = read(grafana(args.monitor), now)
        print(f"{reading.total.percent} of {reading.total.checks} checks succeeded")
    except MonitorError as error:
        # ::warning:: puts the line on the workflow run's summary.
        print(f"::warning::The status page has no uptime figure: {error}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(reading, now), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
