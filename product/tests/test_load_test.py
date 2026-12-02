"""scripts/load_test.py: its own logic, with no network (issue #165)."""

import asyncio
import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx2
import pytest


def _load() -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "scripts" / "load_test.py"
    spec = importlib.util.spec_from_file_location("load_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lt = _load()


def sample(at: float, status: int = 200, expected: bool = True, route: str = "health") -> Any:
    return lt.Sample(route, at, 10.0, status, "", expected)


def test_percentile_nearest_rank():
    values = list(range(1, 101))
    assert lt.percentile(values, 50) == 50
    assert lt.percentile(values, 95) == 95
    assert lt.percentile(values, 99) == 99
    assert lt.percentile([7.0], 99) == 7.0
    assert lt.percentile([], 50) is None


def test_schedule_spacing_and_weighted_mix():
    routes = [lt.ROUTES["health"], lt.ROUTES["interface"]]  # weights 3 and 2
    plan = lt.schedule(2.0, 5.0, routes)
    assert len(plan) == 10
    assert [offset for offset, _ in plan[:3]] == [0.0, 0.5, 1.0]
    names = [route.name for _, route in plan]
    assert names.count("health") == 6 and names.count("interface") == 4
    assert lt.schedule(0, 5, routes) == [] and lt.schedule(1, 5, []) == []


def test_summarize_counts_latency_and_unexpected_5xx():
    samples = [
        sample(0.0),
        sample(0.1, route="interface"),
        sample(0.2, status=502, expected=False),
        sample(0.3, status=0, expected=False),
        lt.Sample("review_meetings", 0.4, 30.0, 409, "run_in_progress", True),
    ]
    summary = lt.summarize(samples)
    assert summary["overall"]["requests"] == 5
    assert summary["routes"]["health"]["statuses"] == {"0": 1, "200": 1, "502": 1}
    # A request with no response has no latency to report.
    assert summary["routes"]["health"]["p99_ms"] == 10.0
    assert [s["status"] for s in summary["unexpected_5xx"]] == [502, 0]
    assert summary["overall"]["unexpected"] == 2


def test_outage_with_marks_measures_window_and_recovery():
    samples = [sample(t / 2) for t in range(0, 40)]  # one request every 0.5 s
    for s in samples:
        if 5.0 <= s.at <= 12.0:  # failing from 5 s until 2 s after the resume mark
            s.status, s.expected = 503, False
    report = lt.outage(samples, lt.Marks(paused_at=4.2, resumed_at=10.0))
    assert report["marked"] is True
    assert report["window_s"] == 5.8
    assert report["errors_in_window"] == 11  # 5.0 .. 10.0
    assert report["first_error_after_pause_s"] == 0.8
    assert report["errors_after_resume"] == 4  # 10.5 .. 12.0
    assert report["recovery_s"] == 2.5  # the first success after the last error, at 12.5


def test_outage_without_marks_uses_the_failure_span():
    samples = [sample(1.0), sample(2.0, 503, False), sample(3.0, 503, False), sample(4.0)]
    report = lt.outage(samples, lt.Marks())
    assert report["marked"] is False
    assert (report["paused_at_s"], report["resumed_at_s"]) == (2.0, 3.0)
    assert report["recovery_s"] == 1.0
    assert lt.outage([sample(1.0)], lt.Marks())["errors_in_window"] == 0


def test_outage_never_recovered():
    samples = [sample(1.0), sample(2.0, 503, False), sample(5.0, 503, False)]
    assert lt.outage(samples, lt.Marks(1.5, 3.0))["recovery_s"] is None


def test_review_body_is_titled_and_inside_the_start_rule():
    body = lt.review_body(datetime(2026, 12, 2, 10, 30, 15, tzinfo=UTC))
    assert body["title"] == "Load test 20261202T103015"
    assert body["start"] == "2027-06-20T10:30:00+00:00"
    assert body["end"] == "2027-06-20T11:00:00+00:00"


def _done(replayed: bool, issue: str = "c1", event: str = "e1") -> dict[str, Any]:
    return {
        "status": "completed",
        "run_id": "r1",
        "replayed": replayed,
        "issue": {"id": issue},
        "event": {"id": event},
    }


IN_PROGRESS = {
    "error": {"code": "run_in_progress"},
    "run": {"run_id": "r1", "issue": None, "event": None},
}


def test_judge_burst_accepts_one_create_and_replays():
    responses = [(201, _done(False))] + [(200, _done(True))] * 15 + [(409, IN_PROGRESS)] * 5
    verdict = lt.judge_burst(responses)
    assert verdict["ok"] is True
    assert (verdict["created"], verdict["replayed"], verdict["in_progress"]) == (1, 15, 5)


@pytest.mark.parametrize(
    ("responses", "problem"),
    [
        ([(201, _done(False)), (201, _done(False))], "2 creates"),
        ([(200, _done(True))], "0 creates"),
        ([(201, _done(False)), (200, _done(True, issue="c2"))], "2 different issue IDs"),
        ([(201, _done(False)), (200, _done(True, event="e2"))], "2 different event IDs"),
        (
            [(201, _done(False)), (503, {"error": {"code": "provider_unavailable"}})],
            "unexpected responses",
        ),
    ],
)
def test_judge_burst_rejects(responses, problem):
    verdict = lt.judge_burst(responses)
    assert verdict["ok"] is False
    assert any(problem in p for p in verdict["problems"])


def test_creates_used_sums_earlier_bursts(tmp_path):
    path = tmp_path / "results.jsonl"
    assert lt.creates_used(path) == 0
    lines = [
        {"run": "burst", "creates_attempted": 1},
        {"run": "expected", "creates_attempted": 0},
        {"run": "burst", "creates_attempted": 1},
    ]
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n", encoding="utf-8")
    assert lt.creates_used(path) == 2


def test_burst_refuses_past_the_create_budget(tmp_path, monkeypatch, capsys):
    path = tmp_path / "results.jsonl"
    path.write_text(json.dumps({"creates_attempted": 5}) + "\n", encoding="utf-8")
    monkeypatch.setenv("PRODUCT_API_KEY", "k")
    assert lt.main(["burst", "--results", str(path)]) == 2
    assert "max 5" in capsys.readouterr().err


def test_pick_routes_skips_signed_in_without_session():
    routes, skipped = lt.pick_routes("health,connections,interface", has_session=False)
    assert [r.name for r in routes] == ["health", "interface"]
    assert skipped == ["connections"]
    with pytest.raises(SystemExit):
        lt.pick_routes("health,agent", has_session=True)


def test_secrets_print_only_set_or_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PRODUCT_API_KEY", "super-secret-key")
    monkeypatch.delenv("LOAD_SESSION_TOKEN", raising=False)
    assert (
        lt.main(["expected", "--routes", "connections", "--results", str(tmp_path / "r.jsonl")])
        == 2
    )
    out = capsys.readouterr()
    assert "PRODUCT_API_KEY: set" in out.out and "LOAD_SESSION_TOKEN: missing" in out.out
    assert "super-secret-key" not in out.out + out.err


def test_runner_sends_headers_and_records_samples():
    seen = []

    def handler(request):
        seen.append(request)
        if request.url.path == lt.REVIEW_PATH:
            return httpx2.Response(201, json=_done(False))
        if request.url.path == "/v1/connections":
            return httpx2.Response(503, json={"error": {"code": "provider_unavailable"}})
        return httpx2.Response(200, text="ok")

    async def go() -> Any:
        transport = httpx2.MockTransport(handler)
        settings = lt.Settings("https://example.test", "key", "tok", [])
        async with httpx2.AsyncClient(base_url=settings.base_url, transport=transport) as client:
            runner = lt.Runner(client, settings)
            await runner.send(lt.ROUTES["connections"])
            await runner.send(lt.REVIEW, method="POST", body={"title": "Load test x"})
            await runner.send(lt.ROUTES["health"])
            return runner.samples

    samples = asyncio.run(go())
    assert seen[0].headers["cookie"] == f"{lt.SESSION_COOKIE}=tok"
    assert "authorization" not in seen[0].headers
    assert seen[1].headers["authorization"] == "Bearer key"
    assert "cookie" not in seen[2].headers
    assert [(s.route, s.status, s.error, s.expected) for s in samples] == [
        ("connections", 503, "provider_unavailable", False),
        ("review_meetings", 201, "", True),
        ("health", 200, "", True),
    ]
