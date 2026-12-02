"""Load test the deployed product (issue #165). Plain Python over httpx2, no other tools.

Four runs, one JSON line each in docs/load-test/results.jsonl:

  expected   a steady low rate over mixed routes
  burst      20 copies of ONE review-meetings body sent at once, plus 20 mixed GETs.
             Exactly one copy may create the run; the rest must be replayed (200) or
             in progress (409 run_in_progress), all naming the same run, issue and event.
  sustained  a steady rate for a fixed time (default 5 minutes)
  failing    the same as sustained while someone pauses a container by hand. Press
             Enter once when it is paused and once when it is resumed; the run reports
             errors inside that window and the time to recover after it.

Routes (deploy/PRODUCT.md): /health and /v1/review-meetings reach m1, /v1/connections
and /v1/auth/session reach api, and every other path (the interface page) reaches web.
No route here calls the agent, the model, Calendar or Trello, except review-meetings
in the burst. /health/providers is left out because it calls the providers.

Secrets come from the environment only and are never printed:
  PRODUCT_API_KEY     Bearer key for POST /v1/review-meetings (burst only)
  LOAD_SESSION_TOKEN  value of the __Host-meeting_session cookie (signed-in routes)
Run with `uv run --env-file .env python scripts/load_test.py <run>`.
"""

import argparse
import asyncio
import json
import math
import os
import sys
import time
from collections import Counter
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2

DEFAULT_BASE_URL = "https://dsm-staging.packapunch.xyz"
RESULTS = Path(__file__).resolve().parents[1] / "docs" / "load-test" / "results.jsonl"
SESSION_COOKIE = "__Host-meeting_session"
REVIEW_PATH = "/v1/review-meetings"
TITLE_PREFIX = "Load test"
MAX_CREATES = 5
BURST_COPIES = 20


@dataclass(frozen=True)
class Route:
    name: str
    path: str
    service: str
    weight: int
    signed_in: bool = False
    expected: frozenset[int] = frozenset({200})


ROUTES: dict[str, Route] = {
    route.name: route
    for route in (
        Route("health", "/health", "m1", 3),
        Route("interface", "/", "web", 2),
        Route("connections", "/v1/connections", "api", 2, signed_in=True),
        Route("session", "/v1/auth/session", "api", 1, signed_in=True),
    )
}
REVIEW = Route("review_meetings", REVIEW_PATH, "m1", 0, expected=frozenset({200, 201, 409}))


@dataclass
class Sample:
    route: str
    at: float  # seconds since the run started, when the request was sent
    latency_ms: float
    status: int  # 0 when no HTTP response arrived
    error: str = ""  # transport error type, or the API's error code
    expected: bool = True


@dataclass
class Marks:
    paused_at: float | None = None
    resumed_at: float | None = None


@dataclass
class Settings:
    base_url: str
    api_key: str
    session: str
    routes: list[Route] = field(default_factory=list)


# ---------- pure logic (tested without network) ----------


def percentile(values: Sequence[float], pct: float) -> float | None:
    """Nearest-rank percentile; None for no values."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return round(ordered[rank - 1], 1)


def schedule(rate: float, duration: float, routes: Sequence[Route]) -> list[tuple[float, Route]]:
    """Evenly spaced send times at ``rate`` per second, routes in weighted round robin."""
    if rate <= 0 or duration <= 0 or not routes:
        return []
    cycle = [route for route in routes for _ in range(route.weight)]
    if not cycle:
        return []
    count = int(rate * duration)
    return [(index / rate, cycle[index % len(cycle)]) for index in range(count)]


def is_unexpected_5xx(sample: Sample) -> bool:
    return sample.status >= 500 or sample.status == 0


def summarize(samples: Sequence[Sample]) -> dict[str, Any]:
    """Per route and overall: counts, p50/p95/p99 latency, status counts, every 5xx."""

    def block(group: Sequence[Sample]) -> dict[str, Any]:
        latencies = [s.latency_ms for s in group if s.status]
        return {
            "requests": len(group),
            "p50_ms": percentile(latencies, 50),
            "p95_ms": percentile(latencies, 95),
            "p99_ms": percentile(latencies, 99),
            "statuses": dict(sorted(Counter(str(s.status) for s in group).items())),
            "unexpected": sum(not s.expected for s in group),
        }

    names = sorted({s.route for s in samples})
    return {
        "overall": block(samples),
        "routes": {name: block([s for s in samples if s.route == name]) for name in names},
        "unexpected_5xx": [asdict(s) for s in samples if is_unexpected_5xx(s) and not s.expected],
    }


def outage(samples: Sequence[Sample], marks: Marks) -> dict[str, Any]:
    """Errors inside the marked window and the time to recover after it.

    Recovery is from the resume mark to the first request after which every request
    met its expected status. Without marks, the window is the span of failed requests.
    """
    ordered = sorted(samples, key=lambda s: s.at)
    failed = [s.at for s in ordered if not s.expected]
    paused, resumed, marked = marks.paused_at, marks.resumed_at, True
    if paused is None or resumed is None:
        marked = False
        if not failed:
            return {"marked": False, "window_s": None, "errors_in_window": 0}
        paused, resumed = failed[0], failed[-1]
    inside = [s for s in ordered if paused <= s.at <= resumed]
    after = [s for s in ordered if s.at > resumed]
    last_failure = max((s.at for s in after if not s.expected), default=None)
    if last_failure is None:
        recovered_at = after[0].at if after else None
    else:
        recovered_at = next((s.at for s in after if s.at > last_failure), None)
    by_route: dict[str, dict[str, int]] = {}
    for s in inside:
        counts = by_route.setdefault(s.route, {"requests": 0, "errors": 0})
        counts["requests"] += 1
        counts["errors"] += not s.expected
    return {
        "marked": marked,
        "paused_at_s": round(paused, 1),
        "resumed_at_s": round(resumed, 1),
        "window_s": round(resumed - paused, 1),
        "requests_in_window": len(inside),
        "errors_in_window": sum(not s.expected for s in inside),
        "errors_in_window_by_route": by_route,
        "first_error_after_pause_s": next(
            (round(s.at - paused, 1) for s in inside if not s.expected), None
        ),
        "errors_after_resume": sum(not s.expected for s in after),
        "recovery_s": None if recovered_at is None else round(recovered_at - resumed, 1),
    }


def review_body(now: datetime) -> dict[str, object]:
    """One unique review-meetings body, 200 days ahead (inside the 365-day rule)."""
    start = (now + timedelta(days=200)).replace(second=0, microsecond=0)
    return {
        "title": f"{TITLE_PREFIX} {now:%Y%m%dT%H%M%S}",
        "start": start.isoformat(),
        "end": (start + timedelta(minutes=30)).isoformat(),
        "agenda": ["Load test burst"],
    }


def _ids(body: dict[str, Any]) -> tuple[object, object, object]:
    run = body.get("run") if "error" in body else body
    if not isinstance(run, dict):
        return None, None, None

    def inner(key: str) -> object:
        value = run.get(key)
        return value.get("id") if isinstance(value, dict) else None

    return run.get("run_id"), inner("issue"), inner("event")


def judge_burst(responses: Iterable[tuple[int, dict[str, Any]]]) -> dict[str, Any]:
    """One create, the rest replayed or in progress, all on one run, issue and event."""
    created = replayed = in_progress = 0
    other: list[str] = []
    runs: set[object] = set()
    issues: set[object] = set()
    events: set[object] = set()
    for status, body in responses:
        error = body.get("error") if isinstance(body.get("error"), dict) else {}
        code = error.get("code", "") if isinstance(error, dict) else ""
        if status == 201 and body.get("replayed") is False:
            created += 1
        elif status == 200 and body.get("replayed") is True:
            replayed += 1
        elif status == 409 and code == "run_in_progress":
            in_progress += 1
        else:
            other.append(f"{status} {code}".strip())
        run_id, issue, event = _ids(body)
        for bucket, value in ((runs, run_id), (issues, issue), (events, event)):
            if value is not None:
                bucket.add(value)
    problems = []
    if created != 1:
        problems.append(f"{created} creates, expected exactly 1")
    if other:
        problems.append(f"unexpected responses: {sorted(Counter(other).items())}")
    for label, values in (("run IDs", runs), ("issue IDs", issues), ("event IDs", events)):
        if len(values) > 1:
            problems.append(f"{len(values)} different {label}")
    return {
        "ok": not problems,
        "created": created,
        "replayed": replayed,
        "in_progress": in_progress,
        "other": other,
        "distinct_runs": len(runs),
        "distinct_issues": len(issues),
        "distinct_events": len(events),
        "problems": problems,
    }


def creates_used(path: Path) -> int:
    """Review-meeting bodies already sent by earlier burst runs (each can create one run)."""
    if not path.exists():
        return 0
    used = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            used += int(json.loads(line).get("creates_attempted", 0))
    return used


def pick_routes(names: str, has_session: bool) -> tuple[list[Route], list[str]]:
    """The requested routes, minus signed-in ones when no session is set."""
    chosen, skipped = [], []
    for name in (n.strip() for n in names.split(",") if n.strip()):
        if name not in ROUTES:
            raise SystemExit(f"error: unknown route {name!r}; choose from {', '.join(ROUTES)}")
        route = ROUTES[name]
        if route.signed_in and not has_session:
            skipped.append(name)
        else:
            chosen.append(route)
    return chosen, skipped


# ---------- network ----------


class Runner:
    def __init__(self, client: httpx2.AsyncClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings
        self.t0 = time.perf_counter()
        self.samples: list[Sample] = []

    def now(self) -> float:
        return time.perf_counter() - self.t0

    async def send(
        self, route: Route, *, method: str = "GET", body: object | None = None
    ) -> tuple[int, dict[str, Any]]:
        headers: dict[str, str] = {}
        if route.signed_in:
            headers["Cookie"] = f"{SESSION_COOKIE}={self.settings.session}"
        if route is REVIEW:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"
        sent = self.now()
        status, error, parsed = 0, "", {}
        try:
            response = await self.client.request(method, route.path, headers=headers, json=body)
            status = response.status_code
            if "json" in response.headers.get("content-type", ""):
                try:
                    data = response.json()
                    parsed = data if isinstance(data, dict) else {}
                except ValueError:
                    parsed = {}
            failure = parsed.get("error")
            if isinstance(failure, dict):
                error = str(failure.get("code", ""))
        except httpx2.HTTPError as exc:
            error = type(exc).__name__
        latency = (self.now() - sent) * 1000
        self.samples.append(
            Sample(
                route.name,
                round(sent, 3),
                round(latency, 1),
                status,
                error,
                status in route.expected,
            )
        )
        return status, parsed

    async def steady(self, rate: float, duration: float) -> None:
        tasks = []
        start = self.now()
        for offset, route in schedule(rate, duration, self.settings.routes):
            delay = start + offset - self.now()
            if delay > 0:
                await asyncio.sleep(delay)
            tasks.append(asyncio.create_task(self.send(route)))
        await asyncio.gather(*tasks)


async def commit_of(client: httpx2.AsyncClient) -> str:
    try:
        response = await client.get("/health")
        value = response.json().get("commit", "")
        return (
            str(value) if response.status_code == 200 else f"unavailable ({response.status_code})"
        )
    except (httpx2.HTTPError, ValueError) as exc:
        return f"unavailable ({type(exc).__name__})"


async def watch_marks(marks: Marks, clock: Callable[[], float]) -> None:
    loop = asyncio.get_running_loop()
    print("Press Enter when the container is PAUSED.", flush=True)
    if not await loop.run_in_executor(None, sys.stdin.readline):
        return
    marks.paused_at = clock()
    print(f"  paused at {marks.paused_at:.1f}s. Press Enter when it is RESUMED.", flush=True)
    if not await loop.run_in_executor(None, sys.stdin.readline):
        return
    marks.resumed_at = clock()
    print(f"  resumed at {marks.resumed_at:.1f}s.", flush=True)


async def burst(runner: Runner) -> dict[str, Any]:
    body = review_body(datetime.now(UTC))
    mixed = runner.settings.routes or [ROUTES["health"]]
    calls: list[Awaitable[tuple[int, dict[str, Any]]]] = [
        runner.send(REVIEW, method="POST", body=body) for _ in range(BURST_COPIES)
    ]
    calls += [runner.send(mixed[i % len(mixed)]) for i in range(BURST_COPIES)]
    results = await asyncio.gather(*calls)
    responses = list(results[:BURST_COPIES])
    # Once the run settles, the same body must replay the same run.
    for _ in range(6):
        status, parsed = await runner.send(REVIEW, method="POST", body=body)
        responses.append((status, parsed))
        if status != 409:
            break
        await asyncio.sleep(5)
    verdict = judge_burst(responses)
    verdict["title"] = body["title"]
    return verdict


async def run(args: argparse.Namespace, settings: Settings) -> dict[str, Any]:
    started = datetime.now(UTC)
    timeout = httpx2.Timeout(60.0, connect=10.0)
    limits = httpx2.Limits(max_connections=100)
    headers = {"User-Agent": "team6-load-test"}
    async with httpx2.AsyncClient(
        base_url=settings.base_url, timeout=timeout, limits=limits, headers=headers
    ) as client:
        commit_start = await commit_of(client)
        runner = Runner(client, settings)
        record: dict[str, Any] = {"creates_attempted": 0}
        if args.run == "burst":
            record["creates_attempted"] = 1
            record["burst"] = await burst(runner)
        elif args.run == "failing":
            marks = Marks()
            watcher = asyncio.create_task(watch_marks(marks, runner.now))
            await runner.steady(args.rate, args.duration)
            watcher.cancel()
            record["outage"] = outage(runner.samples, marks)
        else:
            await runner.steady(args.rate, args.duration)
        commit_end = await commit_of(client)
    return {
        "run": args.run,
        "base_url": settings.base_url,
        "started_at": started.isoformat(timespec="seconds"),
        "ended_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit_start": commit_start,
        "commit_end": commit_end,
        "rate_per_s": None if args.run == "burst" else args.rate,
        "duration_s": None if args.run == "burst" else args.duration,
        "routes": [route.name for route in settings.routes],
        **record,
        **summarize(runner.samples),
        "samples": [asdict(s) for s in runner.samples],
    }


DEFAULTS = {"expected": (1.0, 120.0), "sustained": (5.0, 300.0), "failing": (5.0, 300.0)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load test the product (issue #165).")
    parser.add_argument("run", choices=["expected", "burst", "sustained", "failing"])
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--rate", type=float, help="requests per second")
    parser.add_argument("--duration", type=float, help="seconds")
    parser.add_argument("--routes", default=",".join(ROUTES), help="comma separated")
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    rate, duration = DEFAULTS.get(args.run, (0.0, 0.0))
    args.rate = args.rate if args.rate is not None else rate
    args.duration = args.duration if args.duration is not None else duration

    api_key = os.environ.get("PRODUCT_API_KEY", "").strip()
    session = os.environ.get("LOAD_SESSION_TOKEN", "").strip()
    print(f"PRODUCT_API_KEY: {'set' if api_key else 'missing'}")
    print(f"LOAD_SESSION_TOKEN: {'set' if session else 'missing'}")
    routes, skipped = pick_routes(args.routes, bool(session))
    if skipped:
        print(f"skipping signed-in routes without a session: {', '.join(skipped)}")
    if args.run == "burst":
        if not api_key:
            print("error: the burst needs PRODUCT_API_KEY", file=sys.stderr)
            return 2
        used = creates_used(args.results)
        if used >= MAX_CREATES:
            print(
                f"error: {used} review-meeting creates already used (max {MAX_CREATES})",
                file=sys.stderr,
            )
            return 2
    elif not routes:
        print("error: no routes to load", file=sys.stderr)
        return 2

    settings = Settings(args.base_url.rstrip("/"), api_key, session, routes)
    result = asyncio.run(run(args, settings))
    args.results.parent.mkdir(parents=True, exist_ok=True)
    with args.results.open("a", encoding="utf-8") as out:
        out.write(json.dumps(result) + "\n")

    overall = result["overall"]
    print(
        f"{result['run']}: commit {result['commit_start'][:12]}, {overall['requests']} requests, "
        f"p50 {overall['p50_ms']} ms, p95 {overall['p95_ms']} ms, p99 {overall['p99_ms']} ms"
    )
    for name, block in result["routes"].items():
        print(f"  {name}: {block['requests']} req, p95 {block['p95_ms']} ms, {block['statuses']}")
    print(f"  unexpected 5xx: {len(result['unexpected_5xx'])}")
    for key in ("burst", "outage"):
        if key in result:
            print(f"  {key}: {json.dumps(result[key])}")
    ok = not result["unexpected_5xx"] and result.get("burst", {}).get("ok", True)
    return 0 if ok or args.run == "failing" else 1


if __name__ == "__main__":
    sys.exit(main())
