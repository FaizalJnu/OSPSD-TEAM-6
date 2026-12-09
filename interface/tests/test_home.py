"""The home page: greeting, connection chips, the ask box, and today's jobs."""

import re
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from markupsafe import escape

from meeting_interface import home
from meeting_interface.agent_client import AgentError
from meeting_interface.agent_models import Job, JobProposal, Outcome, OutcomeStatus
from meeting_interface.chat import CHAT_COOKIE
from meeting_interface.connections_client import Connection
from meeting_interface.fake_agent import REVIEW, proposal
from meeting_interface.home import Chip, connection_chips, greeting, todays_jobs
from meeting_interface.messages import AGENT_HELP, JOB_HELP, job_help

TEMPLATES = Path(home.__file__).parent / "templates"
NEW_YORK = ZoneInfo("America/New_York")
# 12:00 in New York on Sunday 6 December 2026.
NOON = datetime(2026, 12, 6, 17, 0, tzinfo=UTC)

ASK = {"text": "prep Friday's sprint review", "time_zone": "America/New_York"}
BACKGROUND = {**ASK, "background": "1", "idempotency_key": "key-1"}
HTMX = {"HX-Request": "true"}


def job(job_id: str, created_at: str, status: str = "proposed", text: str = "") -> Job:
    return Job(
        id=job_id,
        status=status,
        text=text or f"request {job_id}",
        time_zone="America/New_York",
        conversation_id=None,
        proposal=None,
        reply=None,
        error=None,
        created_at=created_at,
    )


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def today_list(page: str) -> str:
    start = page.index('id="today"')
    return page[start : page.index("</div>", start)]


@pytest.fixture
def at_noon(monkeypatch: pytest.MonkeyPatch) -> datetime:
    monkeypatch.setattr(home, "utc_now", lambda: NOON)
    return NOON


# --- Signed out ---


def test_signed_out_home_has_the_greeting_and_sign_in_only(anon, fake_agent, fake_connections):
    page = anon.get("/").text

    assert re.search(r"<h1 class=\"greeting\">Good (morning|afternoon|evening)\.</h1>", page)
    assert "What should we prepare today? Nothing is created until you approve." in page
    assert '<a class="btn" href="/v1/auth/sign-in">Sign in with Google</a>' in page
    assert 'id="ask-form"' not in page
    assert 'class="conns"' not in page
    assert 'id="today"' not in page
    assert fake_agent.tokens == []
    assert fake_connections.calls == []


# --- Signed in ---


def test_signed_in_home_has_the_ask_box_suggestions_and_today(client):
    page = client.get("/").text

    assert 'hx-post="/ask"' in page
    assert '<label for="ask-text" class="visually-hidden">Your request</label>' in page
    assert '<textarea id="ask-text" name="text"' in page
    assert '<input type="checkbox" name="background" value="1">' in page
    assert '<select id="ask-zone" class="tz" name="time_zone">' in page
    assert '<option value="America/New_York" selected>' in page
    assert 'id="idempotency-key" name="idempotency_key" value="' in page
    assert ">Ask the agent</button>" in page
    for suggestion in home.SUGGESTIONS:
        assert f'data-suggestion="{escape(suggestion)}"' in page
    assert ">Today</h2>" in page
    assert '<a class="all" href="/jobs">See all jobs</a>' in page
    assert '<a href="/prepare">Prepare a meeting by hand</a>' in page
    assert "/static/home.js" in page


def test_home_has_no_connections_card(client):
    page = client.get("/").text

    assert 'class="connection"' not in page
    assert "<h2>Connections</h2>" not in page


@pytest.mark.parametrize(
    ("utc", "expected"),
    [
        (datetime(2026, 12, 6, 13, 0, tzinfo=UTC), "Good morning."),  # 08:00 in New York
        (datetime(2026, 12, 6, 18, 0, tzinfo=UTC), "Good afternoon."),  # 13:00
        (datetime(2026, 12, 7, 0, 30, tzinfo=UTC), "Good evening."),  # 19:30
    ],
)
def test_greeting_follows_the_time_of_day_in_the_default_zone(anon, monkeypatch, utc, expected):
    monkeypatch.setattr(home, "utc_now", lambda: utc)

    assert f'<h1 class="greeting">{expected}</h1>' in anon.get("/").text


@pytest.mark.parametrize(
    ("hour", "expected"),
    [(0, "morning"), (11, "morning"), (12, "afternoon"), (17, "afternoon"), (18, "evening")],
)
def test_greeting_boundaries(hour, expected):
    moment = datetime(2026, 12, 6, hour, 59, tzinfo=NEW_YORK)

    assert greeting(moment) == f"Good {expected}."


# --- Connection chips ---


def test_connected_chips_name_the_trello_list(client, fake_connections):
    fake_connections.connections = {
        "google_calendar": Connection("google_calendar", "a@example.com", "connected"),
        "trello": Connection(
            "trello", "a", "connected", {"list_id": "l" * 24, "list_name": "Sprint reviews"}
        ),
    }

    page = client.get("/").text

    assert re.search(r'<span class="pill conn-ok">.*?Google Calendar</span>', page)
    assert re.search(r'<span class="pill conn-ok">.*?Trello: Sprint reviews</span>', page)
    assert re.search(r'<span class="pill conn-ok">.*?Storage</span>', page)
    assert "not connected" not in page
    assert "needs attention" not in page


def test_trello_without_a_list_asks_to_choose_one():
    trello = Connection("trello", "a", "connected")

    chips = connection_chips({"trello": trello})

    assert Chip("Trello: choose a list", "ok", href="/connections") in chips


def test_expired_or_revoked_needs_attention(client, fake_connections):
    fake_connections.connections = {
        "google_calendar": Connection("google_calendar", "a@example.com", "needs_attention"),
    }

    page = client.get("/").text

    assert re.search(
        r'<a class="pill conn-attention" href="/connections">.*?Google Calendar'
        r' <span class="pill-note">needs attention</span></a>',
        page,
    )


def test_missing_connections_link_to_the_connections_page(client):
    page = client.get("/").text

    for label in ("Google Calendar", "Trello"):
        assert re.search(
            rf'<a class="pill conn-off" href="/connections">.*?{label}'
            r' <span class="pill-note">not connected</span></a>',
            page,
        )
    assert re.search(r'<span class="pill conn-ok">.*?Storage</span>', page)


def test_chips_read_the_same_connections_with_the_session(client, fake_connections):
    client.get("/")

    assert fake_connections.calls == [("summaries", "a" * 43, "")]


# --- Asking without the background switch ---


def test_ask_starts_a_conversation_and_opens_the_chat(client, fake_agent):
    response = client.post("/ask", data=ASK, headers=HTMX)

    assert response.status_code == 200
    assert response.headers["hx-redirect"] == "/chat"
    cookie = response.headers["set-cookie"]
    assert f"{CHAT_COOKIE}=c-1" in cookie
    assert "Path=/chat" in cookie
    assert "HttpOnly" in cookie
    assert fake_agent.started == ["America/New_York"]
    assert fake_agent.sent == [("c-1", ASK["text"])]
    assert fake_agent.submitted == []


def test_the_chat_then_shows_the_conversation_and_proposal(client):
    client.post("/ask", data=ASK, headers=HTMX)

    page = client.get("/chat").text

    assert ASK["text"].replace("'", "&#39;") in page
    assert "Here is what I would create." in page
    assert 'hx-post="/proposals/p-1/approve"' in page


def test_ask_without_htmx_redirects_to_the_chat(client):
    response = client.post("/ask", data=ASK, follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/chat"
    assert f"{CHAT_COOKIE}=c-1" in response.headers["set-cookie"]


def test_an_agent_error_stays_on_home_and_says_what_to_do(client, fake_agent):
    fake_agent.next_error = AgentError("busy", "The agent is busy.", retry_after=30)

    response = client.post("/ask", data=ASK, headers=HTMX)

    assert "hx-redirect" not in response.headers
    assert str(escape(AGENT_HELP["busy"].next_step)) in response.text
    assert "Try again in about 30 seconds." in response.text


def test_the_home_page_says_it_is_working_while_it_waits(client):
    page = client.get("/").text

    assert 'hx-indicator="#working"' in page
    assert '<p id="working" class="htmx-indicator" role="status">' in page


# --- Asking in the background ---


def test_background_ask_submits_a_job_like_the_jobs_page(client, fake_agent):
    page = client.post("/ask", data=BACKGROUND, headers=HTMX).text

    assert fake_agent.submitted == [(ASK["text"], "America/New_York", "key-1")]
    assert fake_agent.sent == []
    assert "Job started. You can close this page." in page
    assert '<a href="/jobs/j-1">Follow this job</a>' in page


def test_the_new_job_is_at_the_top_of_today_and_glows(client, fake_agent):
    fake_agent.add_job(job("j-0", now_iso(), text="earlier request"))

    page = client.post("/ask", data={**BACKGROUND, "text": "newer request"}, headers=HTMX).text

    listed = today_list(page)
    assert 'id="today" class="today refreshed" hx-swap-oob="true"' in page
    assert listed.index("newer request") < listed.index("earlier request")
    assert '<li class="job-card new" data-job-status="queued" data-pill="wait">' in listed
    assert "Waiting to start" in listed


def test_the_job_is_listed_on_the_home_page_after(client):
    client.post("/ask", data=BACKGROUND, headers=HTMX)

    listed = today_list(client.get("/").text)

    assert '<a class="t" href="/jobs/j-1">' in listed
    assert "Submitted today, " in listed


def test_each_background_ask_returns_a_new_key(client):
    page = client.post("/ask", data=BACKGROUND, headers=HTMX).text

    found = re.search(r'name="idempotency_key" value="([^"]+)" hx-swap-oob="true"', page)
    assert found is not None
    assert found.group(1) != "key-1"


def test_the_same_key_twice_is_one_job(client, fake_agent):
    client.post("/ask", data=BACKGROUND, headers=HTMX)
    client.post("/ask", data=BACKGROUND, headers=HTMX)

    assert list(fake_agent.jobs) == ["j-1"]


def test_a_bad_key_is_replaced_like_the_jobs_page(client, fake_agent):
    client.post("/ask", data={**BACKGROUND, "idempotency_key": "has space"}, headers=HTMX)

    assert fake_agent.submitted[0][2] != "has space"


@pytest.mark.parametrize("code", ["job_limit", "idempotency_conflict", "writes_paused"])
def test_a_failed_submit_shows_the_jobs_page_help(client, fake_agent, code):
    fake_agent.next_error = AgentError(code, "x", retry_after=60)

    page = client.post("/ask", data=BACKGROUND, headers=HTMX).text

    assert str(escape(JOB_HELP[code].title)) in page
    assert str(escape(JOB_HELP[code].next_step)) in page
    assert "Job started" not in page


def test_background_ask_without_htmx_returns_home(client, fake_agent):
    response = client.post("/ask", data=BACKGROUND, follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert list(fake_agent.jobs) == ["j-1"]


# --- Asking: input and session ---


def test_an_empty_request_is_not_sent(client, fake_agent):
    page = client.post("/ask", data={**BACKGROUND, "text": "  "}, headers=HTMX).text

    assert "Type a request first." in page
    assert fake_agent.sent == []
    assert fake_agent.submitted == []


def test_signed_out_ask_says_to_sign_in_and_calls_nothing(anon, fake_agent):
    page = anon.post("/ask", data=BACKGROUND, headers=HTMX).text

    assert "Sign in with Google" in page
    assert fake_agent.tokens == []


# --- Today ---


def test_today_shows_only_todays_jobs_newest_first_and_at_most_five(client, fake_agent, at_noon):
    # 04:00 UTC is still 5 December in New York, so it is not today.
    fake_agent.add_job(job("j-old", "2026-12-06T04:00:00+00:00"))
    for minute in range(7):
        fake_agent.add_job(job(f"j-{minute}", f"2026-12-06T15:0{minute}:00+00:00"))

    listed = today_list(client.get("/").text)

    shown = re.findall(r'href="/jobs/(j-[^"]+)"', listed)
    assert shown == ["j-6", "j-5", "j-4", "j-3", "j-2"]
    assert "Submitted today, 10:06" in listed


def test_todays_jobs_uses_the_date_in_the_zone():
    jobs = [
        job("late", "2026-12-07T04:30:00+00:00"),  # 23:30 on the 6th in New York
        job("early", "2026-12-06T04:30:00+00:00"),  # 23:30 on the 5th
        job("bad", "not a time"),
    ]

    assert [j.id for j in todays_jobs(jobs, NOON, NEW_YORK)] == ["late"]


def test_an_empty_today_says_how_to_start(client):
    page = client.get("/").text

    assert "No jobs today. Ask above, or turn on Run in the background." in page


def test_each_card_has_the_status_pill_text(client, fake_agent):
    for job_id, status in (("j-1", "queued"), ("j-2", "running"), ("j-3", "failed")):
        fake_agent.add_job(job(job_id, now_iso(), status))
    fake_agent.add_job(replace(job("j-4", now_iso()), proposal=JobProposal("p-4", "h", "pending")))

    listed = today_list(client.get("/").text)

    assert '<span class="st ready"><i aria-hidden="true"></i>Ready for your approval</span>' in (
        listed
    )
    assert '<span class="st fail">Failed</span>' in listed
    assert '<span class="st run"><i aria-hidden="true"></i>Running</span>' in listed
    assert '<span class="st wait">Waiting to start<span aria-hidden="true">' in listed


@pytest.mark.parametrize(
    ("status", "outcome", "pill"),
    [
        ("executed", OutcomeStatus.SUCCEEDED, '<span class="st done">Done</span>'),
        ("executed", OutcomeStatus.FAILED, '<span class="st fail">Failed</span>'),
        (
            "executed",
            OutcomeStatus.UNCERTAIN,
            '<span class="st unsure">Not sure it happened</span>',
        ),
        ("rejected", None, '<span class="st plain">Rejected</span>'),
    ],
)
def test_a_decided_proposal_sets_the_pill(client, fake_agent, status, outcome, pill):
    """Once the job's proposal is decided, its pill follows it, not "ready" (#227)."""
    outcomes = [] if outcome is None else [Outcome(0, REVIEW.kind, outcome)]
    fake_agent.add_job(
        replace(job("j-1", now_iso()), proposal=JobProposal("p-1", "h", status)),
        proposal("p-1", status, proposal_hash="h", outcomes=outcomes),
    )

    listed = today_list(client.get("/").text)

    assert pill in listed
    assert "Ready for your approval" not in listed
    assert 'data-pill="ready"' not in listed


def test_today_refreshes_while_a_job_waits_or_runs(client, fake_agent):
    fake_agent.add_job(job("j-1", now_iso(), "running"))
    fake_agent.add_job(job("j-2", now_iso(), "queued"))

    listed = today_list(client.get("/").text)

    assert 'hx-get="/today?watching=j-2%2Cj-1"' in listed
    assert 'hx-trigger="every 5s"' in listed
    assert 'hx-swap="outerHTML"' in listed
    assert 'class="today"' in listed  # the first load rises in


def test_today_stops_refreshing_when_every_job_has_ended(client, fake_agent):
    fake_agent.add_job(job("j-1", now_iso(), "failed"))

    assert "hx-get" not in today_list(client.get("/").text)


def test_a_job_that_became_ready_pops_once(client, fake_agent):
    fake_agent.add_job(job("j-1", now_iso(), "proposed"))
    fake_agent.add_job(job("j-2", now_iso(), "proposed"))

    page = client.get("/today?watching=j-1").text

    assert 'class="today refreshed"' in page
    assert '<span class="st ready pop">' in page
    assert page.count(" pop") == 1


def test_a_refresh_ignores_ids_that_are_not_job_ids(client, fake_agent):
    fake_agent.add_job(job("j-1", now_iso(), "proposed"))

    page = client.get("/today?watching=<b>,j-1").text

    assert "<b>" not in page
    assert '<span class="st ready pop">' in page


def test_signed_out_refresh_says_to_sign_in(anon, fake_agent):
    page = anon.get("/today").text

    assert "Sign in with Google" in page
    assert fake_agent.tokens == []


def test_a_list_that_cannot_be_read_says_what_to_do(client, fake_agent):
    fake_agent.next_error = AgentError("busy", "The agent is busy.", retry_after=30)

    page = client.get("/").text

    listed = today_list(page)
    assert 'role="alert"' in listed
    assert str(escape(job_help("busy").next_step)) in listed
    assert 'id="ask-form"' in page


def test_markup_in_a_job_request_is_escaped(client, fake_agent):
    fake_agent.add_job(job("j-1", now_iso(), text='<img src=x onerror="alert(1)">'))

    page = client.get("/").text

    assert "<img src=x" not in page
    assert "&lt;img src=x" in page


# --- Menu, theme and the policy ---


@pytest.mark.parametrize(
    ("path", "current"),
    [
        ("/", "/"),
        ("/chat", "/chat"),
        ("/jobs", "/jobs"),
        ("/jobs/j-1", "/jobs"),
        ("/prepare", "/prepare"),
        ("/connections", "/connections"),
        ("/agendas", "/agendas"),
        ("/agenda?path=/reviews/missing.md", "/agendas"),
        ("/usage", "/usage"),
    ],
)
def test_the_menu_highlights_the_current_page(client, path, current):
    page = client.get(path).text
    menu = page[page.index('<nav class="nav"') : page.index("</nav>")]

    assert re.findall(r'<a href="([^"]+)"', menu) == [
        "/",
        "/chat",
        "/jobs",
        "/prepare",
        "/connections",
        "/agendas",
        "/usage",
    ]
    assert re.findall(r'<a href="([^"]+)" class="cur" aria-current="page">', menu) == [current]


def test_the_header_has_the_email_theme_button_and_sign_out(client):
    page = client.get("/").text

    assert "Signed in as </span>a@example.com" in page
    assert 'id="theme-toggle"' in page
    assert '<svg class="moon"' in page
    assert '<svg class="sun"' in page
    assert ">Sign out</button>" in page


def test_the_theme_script_runs_before_paint(client):
    page = client.get("/").text

    assert re.search(r'<script src="/static/theme\.js\?v=[0-9a-f]{10}"></script>', page)
    assert page.index("/static/theme.js") < page.index("/static/app.css")


def test_the_theme_script_guards_storage(client):
    script = client.get("/static/theme.js").text

    assert script.count("localStorage") == 2
    assert script.count("try {") == 2


@pytest.mark.parametrize(
    "font",
    [
        "Inter-Regular.woff2",
        "Inter-Medium.woff2",
        "Inter-SemiBold.woff2",
        "newsreader-latin-400-normal.woff2",
    ],
)
def test_fonts_are_served_from_this_site(client, font):
    assert client.get(f"/static/fonts/{font}").status_code == 200
    assert f'url("fonts/{font}")' in client.get("/static/app.css").text


def test_each_font_ships_with_its_license(client):
    for name in ("Inter-OFL.txt", "Newsreader-OFL.txt"):
        assert "SIL OPEN FONT LICENSE" in client.get(f"/static/fonts/{name}").text


def test_the_stylesheet_loads_nothing_from_outside(client):
    css = client.get("/static/app.css").text

    assert "http" not in css
    assert "@import" not in css
    assert "prefers-reduced-motion: reduce" in css


def test_no_template_has_a_style_attribute_or_inline_script():
    for template in TEMPLATES.rglob("*.html"):
        text = template.read_text(encoding="utf-8")
        assert not re.search(r"\sstyle\s*=", text), template.name
        assert "<style" not in text, template.name
        for tag in re.findall(r"<script\b[^>]*>", text):
            assert "src=\"{{ static_url('" in tag, template.name
        assert not re.search(r"\son[a-z]+\s*=", text), template.name
