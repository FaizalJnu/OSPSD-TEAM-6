"""scripts/build_status_page.py: the uptime figure, the verdict and what the page says
when the monitor can't be read. No network: a fake answers as Prometheus would."""

import http.client
import importlib.util
import io
import json
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import ModuleType

import pytest


def _load() -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "scripts" / "build_status_page.py"
    spec = importlib.util.spec_from_file_location("build_status_page", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


page = _load()
NOW = datetime(2026, 12, 16, 14, 20, tzinfo=UTC)  # 9:20 am Eastern


type Ask = Callable[[str, dict[str, str]], list[dict[str, object]]]


def monitor(hours: dict[datetime, tuple[int, int]], latest: str | None = "1") -> Ask:
    """Answers like Prometheus. ``hours`` maps an hour's start to (checks, passed)."""

    def ask(path: str, params: dict[str, str]) -> list[dict[str, object]]:
        if path == "query":
            return [{"value": [0, latest]}] if latest is not None else []
        index = 0 if "count_over_time" in params["query"] else 1
        values = [
            [int((start + timedelta(hours=1)).timestamp()), str(counts[index])]
            for start, counts in hours.items()
        ]
        return [{"values": values}] if values else []

    return ask


def test_the_figure_adds_every_hour_and_splits_days_at_eastern_midnight():
    reading = page.read(
        monitor(
            {
                datetime(2026, 12, 16, 4, tzinfo=UTC): (120, 108),  # 11 pm on December 15
                datetime(2026, 12, 16, 5, tzinfo=UTC): (120, 120),  # midnight on December 16
            }
        ),
        NOW,
    )

    assert reading.total == page.Tally(240, 228)
    assert reading.days == {
        date(2026, 12, 15): page.Tally(120, 108),
        date(2026, 12, 16): page.Tally(120, 120),
    }


def test_the_query_covers_30_days_and_the_hour_in_progress():
    asked = []

    def ask(path, params):
        asked.append(params)
        return []

    assert page.hourly(ask, "count_over_time", NOW) == {}

    assert asked[0]["query"] == ('sum(count_over_time(probe_success{job="health",env="prod"}[1h]))')
    assert int(asked[0]["end"]) == datetime(2026, 12, 16, 15, tzinfo=UTC).timestamp()
    assert int(asked[0]["start"]) == datetime(2026, 11, 16, 14, tzinfo=UTC).timestamp()


@pytest.mark.parametrize(
    ("passed", "percent", "met"),
    [
        (100_000, "100.00%", True),
        (99_999, "99.99%", True),  # never rounded up to 100
        (99_000, "99.00%", True),
        (98_999, "98.99%", False),  # never rounded up to the target
    ],
)
def test_the_percentage_rounds_down_and_agrees_with_the_verdict(passed, percent, met):
    tally = page.Tally(100_000, passed)

    assert (tally.percent, tally.met) == (percent, met)


@pytest.mark.parametrize(
    ("failed", "text"),
    [
        (1, "about 30 seconds"),
        (12, "about 6 minutes"),
        (480, "about 4 hours"),
    ],
)
def test_failed_checks_become_a_duration(failed, text):
    assert page.duration(failed) == text


def test_the_page_shows_the_figure_the_verdict_and_the_time():
    hours = {datetime(2026, 12, 9, 22, tzinfo=UTC): (2000, 1988)}

    html = page.render(page.read(monitor(hours), NOW), NOW)

    assert "Production is up" in html
    assert "December 16, 2026, 9:20 am Eastern" in html
    assert "<strong>99.40%</strong>" in html
    assert "Target met" in html
    assert "2,000 checks ran. 12 failed, about 6 minutes in total." in html


def test_a_missed_target_and_a_failing_check_are_shown():
    hours = {datetime(2026, 12, 9, 22, tzinfo=UTC): (100, 90)}

    html = page.render(page.read(monitor(hours, latest="0"), NOW), NOW)

    assert "Production is down" in html
    assert "Target not met" in html


def test_no_recent_check_means_unknown_not_up():
    hours = {datetime(2026, 12, 9, 22, tzinfo=UTC): (100, 100)}

    html = page.render(page.read(monitor(hours, latest=None), NOW), NOW)

    assert "We don't know if production is up" in html
    assert "<strong>100.00%</strong>" in html


def test_a_monitor_without_checks_is_an_error_not_100_percent():
    with pytest.raises(page.MonitorError):
        page.read(monitor({}), NOW)


@pytest.mark.parametrize(
    "failure",
    [
        OSError("refused"),
        TimeoutError("slow"),
        http.client.IncompleteRead(b""),
    ],
)
def test_an_unreachable_monitor_still_publishes_a_page_that_says_so(
    failure, monkeypatch, tmp_path, capsys
):
    calls = []

    def urlopen(url, timeout):
        calls.append(url)
        raise failure

    monkeypatch.setattr(page.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(page.time, "sleep", lambda seconds: None)
    out = tmp_path / "site" / "index.html"

    assert page.main(["--out", str(out)]) == 0

    html = out.read_text(encoding="utf-8")
    assert "there is no current figure" in html
    assert "We don't know if production is up" in html
    assert "Target met" not in html
    assert "::warning::" in capsys.readouterr().out
    assert len(calls) == 3


@pytest.mark.parametrize("body", [b"<html>sign in</html>", b'{"status":"error"}', b"[]"])
def test_an_unexpected_answer_is_a_monitor_error(body, monkeypatch):
    monkeypatch.setattr(page.urllib.request, "urlopen", lambda url, timeout: io.BytesIO(body))

    with pytest.raises(page.MonitorError):
        page.grafana("https://monitor.example", pause=0)("query", {"query": "up"})


def test_one_failed_attempt_is_retried(monkeypatch):
    answers = [OSError("reset"), io.BytesIO(json.dumps({"data": {"result": []}}).encode())]

    def urlopen(url, timeout):
        answer = answers.pop(0)
        if isinstance(answer, OSError):
            raise answer
        return answer

    monkeypatch.setattr(page.urllib.request, "urlopen", urlopen)

    assert page.grafana("https://monitor.example", pause=0)("query", {"query": "up"}) == []
