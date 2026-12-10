"""A person submits a background job, follows it, approves its proposal or cancels it."""

import re
from dataclasses import replace

import pytest
from markupsafe import escape

from meeting_interface.agent_client import AgentError
from meeting_interface.agent_models import (
    Job,
    JobError,
    JobProposal,
    Outcome,
    OutcomeStatus,
    Proposal,
)
from meeting_interface.fake_agent import REVIEW, proposal
from meeting_interface.jobs import job_state
from meeting_interface.messages import JOB_FAILURES, JOB_HELP, STOP_REASONS, agent_help
from tests.test_reply_text import STAGING_REPLY

SUBMIT = {
    "text": "prepare my next review",
    "time_zone": "America/New_York",
    "idempotency_key": "key-1",
}


def job(job_id: str = "j-1", status: str = "queued", **changes: object) -> Job:
    fields: dict[str, object] = {
        "id": job_id,
        "status": status,
        "text": "prepare my next review",
        "time_zone": "America/New_York",
        "conversation_id": "c-7",
        "proposal": None,
        "reply": None,
        "error": None,
        "created_at": "2026-11-24T15:00:00+00:00",
    }
    return Job(**{**fields, **changes})  # type: ignore[arg-type]


def proposed(job_id: str = "j-1") -> Job:
    return job(
        job_id,
        "proposed",
        reply="Here is your next review. Approve it to go ahead.",
        proposal=JobProposal("p-9", "hash-p-9", "pending"),
        finished_at="2026-11-24T15:00:40+00:00",
    )


def key_in(page: str) -> str:
    found = re.search(r'id="idempotency-key" name="idempotency_key" value="([^"]+)"', page)
    assert found is not None
    return found.group(1)


# --- The page and the menu ---


def test_jobs_is_in_the_menu_next_to_ask_the_agent(client):
    page = client.get("/chat").text
    menu = page[page.index('<nav class="nav"') : page.index("</nav>")]

    links = re.findall(r'<a href="([^"]+)"', menu)
    assert links.index("/jobs") == links.index("/chat") + 1
    assert ">Jobs</a>" in menu


def test_jobs_page_has_the_form_with_a_key_and_the_time_zone(client):
    page = client.get("/jobs").text

    assert 'hx-post="/jobs"' in page
    assert 'name="text"' in page
    assert '<option value="America/New_York" selected>' in page
    assert len(key_in(page)) >= 20


def test_every_page_load_gets_a_fresh_key(client):
    assert key_in(client.get("/jobs").text) != key_in(client.get("/jobs").text)


def test_signed_out_person_is_asked_to_sign_in(anon, fake_agent):
    page = anon.get("/jobs").text

    assert "Sign in to use background jobs" in page
    assert 'hx-post="/jobs"' not in page
    assert fake_agent.tokens == []


# --- Submitting ---


def test_submit_sends_the_text_zone_and_key(client, fake_agent):
    page = client.post("/jobs", data=SUBMIT).text

    assert fake_agent.submitted == [("prepare my next review", "America/New_York", "key-1")]
    assert 'href="/jobs/j-1"' in page
    assert "close the page" in page


def test_each_submit_returns_a_new_key_for_the_next_one(client, fake_agent):
    page = client.post("/jobs", data=SUBMIT).text

    assert 'hx-swap-oob="true"' in page
    assert key_in(page) != "key-1"
    client.post("/jobs", data={**SUBMIT, "idempotency_key": key_in(page)})
    assert len(fake_agent.jobs) == 2


def test_the_same_key_twice_is_one_job(client, fake_agent):
    client.post("/jobs", data=SUBMIT)
    client.post("/jobs", data=SUBMIT)

    assert len(fake_agent.submitted) == 2
    assert list(fake_agent.jobs) == ["j-1"]


def test_a_missing_or_bad_key_is_replaced_with_a_fresh_one(client, fake_agent):
    client.post("/jobs", data={**SUBMIT, "idempotency_key": ""})
    client.post("/jobs", data={**SUBMIT, "idempotency_key": "has space"})

    first, second = (key for _, _, key in fake_agent.submitted)
    assert first and second and first != second and " " not in second


def test_an_unknown_time_zone_falls_back_like_the_chat(client, fake_agent):
    client.post("/jobs", data={**SUBMIT, "time_zone": "Mars/Base"})

    assert fake_agent.submitted[0][1] == "America/New_York"


def test_empty_request_is_not_sent(client, fake_agent):
    page = client.post("/jobs", data={**SUBMIT, "text": "  "}).text

    assert fake_agent.submitted == []
    assert "Type a request first." in page


def test_submit_refreshes_the_list(client, fake_agent):
    page = client.post("/jobs", data=SUBMIT).text

    assert 'id="jobs"' in page
    assert "Waiting to start" in page


def test_signed_out_submit_says_to_sign_in(anon, fake_agent):
    page = anon.post("/jobs", data=SUBMIT).text

    assert "Your session has ended" in page
    assert fake_agent.submitted == []


# --- The list ---


def test_list_shows_each_job_with_its_status(client, fake_agent):
    fake_agent.add_job(job("j-1", "failed", error=JobError("expired", "x")))
    fake_agent.add_job(proposed("j-2"))

    page = client.get("/jobs").text

    assert 'href="/jobs/j-1"' in page and 'href="/jobs/j-2"' in page
    assert "Failed" in page and "Ready for your approval" in page
    assert "Tue 24 Nov 2026, 10:00 (America/New_York)" in page


def test_list_refreshes_while_a_job_is_queued_or_running(client, fake_agent):
    fake_agent.add_job(job("j-1", "running"))

    page = client.get("/jobs").text

    assert 'hx-get="/jobs/list"' in page
    assert 'hx-trigger="every 5s"' in page


def test_list_stops_refreshing_when_every_job_has_ended(client, fake_agent):
    fake_agent.add_job(proposed("j-1"))
    fake_agent.add_job(job("j-2", "cancelled"))

    assert 'hx-get="/jobs/list"' not in client.get("/jobs").text
    assert 'hx-get="/jobs/list"' not in client.get("/jobs/list").text


def test_an_empty_list_says_so(client):
    assert "No jobs yet" in client.get("/jobs").text


# --- A job's detail ---


def test_a_queued_job_refreshes_and_can_be_cancelled(client, fake_agent):
    fake_agent.add_job(job("j-1", "queued"))

    page = client.get("/jobs/j-1").text

    assert "Waiting to start" in page
    assert 'hx-get="/jobs/j-1/status"' in page
    assert 'hx-post="/jobs/j-1/cancel"' in page


def test_a_running_job_can_be_cancelled(client, fake_agent):
    fake_agent.add_job(job("j-1", "running", started_at="2026-11-24T15:00:05+00:00"))

    page = client.get("/jobs/j-1/status").text

    assert 'hx-post="/jobs/j-1/cancel"' in page
    assert "Started" in page


def test_cancel_marks_the_job_cancelled(client, fake_agent):
    fake_agent.add_job(job("j-1", "queued"))

    page = client.post("/jobs/j-1/cancel").text

    assert fake_agent.cancelled == ["j-1"]
    assert "This job was cancelled." in page
    assert 'hx-post="/jobs/j-1/cancel"' not in page
    assert 'hx-get="/jobs/j-1/status"' not in page


def test_a_proposed_job_shows_the_chat_proposal_card_with_approve(client, fake_agent):
    fake_agent.add_job(proposed("j-1"))

    page = client.get("/jobs/j-1").text

    assert "Here is your next review. Approve it to go ahead." in page
    assert "Current proposal" in page
    assert "Fri 27 Nov 2026" in page and "Open bugs" in page
    assert 'name="proposal_hash" value="hash-p-9"' in page
    assert 'hx-post="/proposals/p-9/approve"' in page
    assert 'hx-post="/proposals/p-9/reject"' in page
    assert 'id="thinking"' in page  # Approve's progress note
    assert "Cancel</button>" not in page
    assert "every 3s" not in page  # it reads the job again only once the proposal is decided
    assert 'hx-trigger="proposal-decided from:body"' in page


def test_approving_a_jobs_proposal_uses_the_chat_route(client, fake_agent):
    fake_agent.add_job(proposed("j-1"))

    page = client.post("/proposals/p-9/approve", data={"proposal_hash": "hash-p-9"}).text

    assert fake_agent.approvals == [("p-9", "hash-p-9")]
    assert 'data-outcome="succeeded"' in page


def test_an_executed_proposal_shows_what_happened(client, fake_agent):
    fake_agent.add_job(job("j-1", "proposed", proposal=JobProposal("p-9", "hash-p-9", "executed")))

    page = client.get("/jobs/j-1").text

    assert "What happened" in page
    assert "Approve</button>" not in page


# --- A decided proposal sets the job's label (#227) ---

DECIDED = [
    ("executed", OutcomeStatus.SUCCEEDED, "Done"),
    ("executed", OutcomeStatus.FAILED, "Failed"),
    ("executed", OutcomeStatus.UNCERTAIN, "Not sure it happened"),
    ("rejected", None, "Rejected"),
]


def decided(status: str, outcome: OutcomeStatus | None = None) -> tuple[Job, Proposal]:
    """A proposed job whose proposal is now ``status``, and that proposal in full."""
    outcomes = [] if outcome is None else [Outcome(0, REVIEW.kind, outcome)]
    full = proposal("p-9", status, proposal_hash="hash-p-9", outcomes=outcomes)
    return replace(proposed("j-1"), proposal=JobProposal("p-9", "hash-p-9", status)), full


@pytest.mark.parametrize(("status", "outcome", "label"), DECIDED)
def test_a_decided_proposal_sets_the_job_page_header(client, fake_agent, status, outcome, label):
    fake_agent.add_job(*decided(status, outcome))

    page = client.get("/jobs/j-1").text

    assert f"<h1>{label}</h1>" in page
    assert "Ready for your approval" not in page
    assert "Approve</button>" not in page


@pytest.mark.parametrize(("status", "outcome", "label"), DECIDED)
def test_a_decided_proposal_sets_the_jobs_list_label(client, fake_agent, status, outcome, label):
    fake_agent.add_job(*decided(status, outcome))

    page = client.get("/jobs").text

    assert f'<span class="status">{label}</span>' in page
    assert "Ready for your approval" not in page


def test_an_undecided_proposal_is_still_ready_for_approval(client, fake_agent):
    fake_agent.add_job(proposed("j-1"))

    assert "<h1>Ready for your approval</h1>" in client.get("/jobs/j-1").text
    listed = client.get("/jobs").text
    assert '<span class="status">Ready for your approval</span>' in listed
    assert 'data-job-state="proposed"' in listed


def test_after_approving_the_job_says_done(client, fake_agent):
    fake_agent.add_job(proposed("j-1"))

    response = client.post("/proposals/p-9/approve", data={"proposal_hash": "hash-p-9"})

    assert response.headers["HX-Trigger"] == "proposal-decided"  # the job page reads it again
    page = client.get("/jobs/j-1/status").text
    assert "<h1>Done</h1>" in page
    assert "Approve</button>" not in page
    assert 'hx-trigger="proposal-decided from:body"' not in page
    assert '<span class="status">Done</span>' in client.get("/jobs").text


def test_after_rejecting_the_job_says_rejected(client, fake_agent):
    fake_agent.add_job(proposed("j-1"))

    client.post("/proposals/p-9/reject")

    assert "<h1>Rejected</h1>" in client.get("/jobs/j-1").text


def test_a_failed_approval_leaves_the_job_ready(client, fake_agent):
    fake_agent.add_job(proposed("j-1"))
    fake_agent.next_error = AgentError("stale_proposal", "x")

    response = client.post("/proposals/p-9/approve", data={"proposal_hash": "hash-p-9"})

    assert "HX-Trigger" not in response.headers
    fake_agent.next_error = None
    assert "<h1>Ready for your approval</h1>" in client.get("/jobs/j-1").text


def test_an_executed_proposal_without_its_outcomes_is_not_called_done():
    executed = decided("executed")[0]

    assert job_state(executed) == "executed"
    assert job_state(executed, decided("executed")[1]) == "uncertain"  # none reported


def test_mixed_outcomes_are_never_called_done():
    executed, full = decided("executed")
    ran = [
        Outcome(0, REVIEW.kind, OutcomeStatus.SUCCEEDED),
        Outcome(1, REVIEW.kind, OutcomeStatus.FAILED),
    ]

    assert job_state(executed, replace(full, outcomes=ran)) == "failed"
    unsure = [*ran, Outcome(2, REVIEW.kind, OutcomeStatus.UNCERTAIN)]
    assert job_state(executed, replace(full, outcomes=unsure)) == "uncertain"


def test_another_proposal_does_not_set_the_label():
    executed, full = decided("executed", OutcomeStatus.SUCCEEDED)

    assert job_state(executed, replace(full, id="p-other")) == "executed"


def test_a_jobs_own_status_wins_until_it_is_proposed():
    for status in ("queued", "running", "needs_input", "failed", "cancelled", "expired"):
        assert job_state(job("j-1", status), decided("rejected")[1]) == status


def test_a_job_that_answered_offers_the_chat(client, fake_agent):
    fake_agent.add_job(job("j-1", "needs_input", reply="Which review do you mean?"))

    page = client.get("/jobs/j-1").text

    assert "Which review do you mean?" in page
    assert 'action="/jobs/j-1/continue"' in page
    assert "Approve" not in page


def test_answer_in_the_chat_opens_the_jobs_conversation(client, fake_agent):
    fake_agent.add_job(job("j-1", "needs_input", reply="Which review?"))

    response = client.post("/jobs/j-1/continue", follow_redirects=False)

    assert response.status_code == 303 and response.headers["location"] == "/chat"
    assert "chat_conversation=c-7" in response.headers["set-cookie"]
    assert "Path=/chat" in response.headers["set-cookie"]


def test_a_failed_job_says_what_to_do(client, fake_agent):
    fake_agent.add_job(job("j-1", "failed", error=JobError("expired", "x")))
    fake_agent.add_job(job("j-2", "failed", error=JobError("worker_lost", "x")))
    fake_agent.add_job(job("j-3", "failed", error=JobError("timeout", "x")))

    assert str(escape(JOB_FAILURES["expired"])) in client.get("/jobs/j-1").text
    assert str(escape(JOB_FAILURES["worker_lost"])) in client.get("/jobs/j-2").text
    assert str(escape(STOP_REASONS["timeout"])) in client.get("/jobs/j-3").text


def test_markup_in_a_job_is_escaped(client, fake_agent):
    fake_agent.add_job(
        job("j-1", "needs_input", text="<script>x()</script>", reply="<img src=x onerror=y>")
    )

    page = client.get("/jobs/j-1").text

    assert "<script>x()</script>" not in page and "<img src=x" not in page
    assert "&lt;script&gt;" in page


# --- Errors say what to do next ---


def test_over_the_job_limit_says_how_long_to_wait(client, fake_agent):
    fake_agent.next_error = AgentError("job_limit", "x", retry_after=60)

    page = client.post("/jobs", data=SUBMIT).text

    assert str(escape(JOB_HELP["job_limit"].next_step)) in page
    assert "about 60 seconds" in page


def test_a_key_used_for_another_request_says_reload(client, fake_agent):
    client.post("/jobs", data=SUBMIT)

    page = client.post("/jobs", data={**SUBMIT, "text": "something else"}).text

    assert str(escape(JOB_HELP["idempotency_conflict"].next_step)) in page
    assert key_in(page) != "key-1"


def test_paused_writes_say_so(client, fake_agent):
    fake_agent.next_error = AgentError("writes_paused", "x")

    page = client.post("/jobs", data=SUBMIT).text

    assert str(escape(JOB_HELP["writes_paused"].next_step)) in page


def test_unknown_job_says_go_back_to_the_list(client, fake_agent):
    page = client.get("/jobs/j-404").text

    assert str(escape(JOB_HELP["not_found"].next_step)) in page


def test_a_job_id_that_is_not_one_is_not_sent(client, fake_agent):
    page = client.get("/jobs/a%3Fb").text

    assert str(escape(JOB_HELP["not_found"].next_step)) in page


def test_unreachable_agent_on_the_list_says_what_to_do(client, fake_agent):
    fake_agent.next_error = AgentError("api_unreachable", "down")

    page = client.get("/jobs").text

    assert str(escape(agent_help("api_unreachable").next_step)) in page


def test_cancel_errors_say_what_to_do(client, fake_agent):
    fake_agent.next_error = AgentError("writes_paused", "x")

    page = client.post("/jobs/j-1/cancel").text

    assert str(escape(JOB_HELP["writes_paused"].next_step)) in page


def test_every_documented_job_error_has_its_own_help():
    for code in ("job_limit", "idempotency_conflict", "writes_paused", "not_found"):
        assert code in JOB_HELP
    for code in ("expired", "worker_lost", "interrupted", "internal_error"):
        assert code in JOB_FAILURES


def test_the_local_demo_moves_a_job_one_step_per_read(client, fake_agent):
    fake_agent.advance_jobs = True
    submitted = client.post("/jobs", data=SUBMIT).text  # its list read is the first step

    assert "Running" in submitted
    finished = client.get("/jobs/j-1").text

    assert "Ready for your approval" in finished
    assert 'hx-post="/proposals/p-j-1/approve"' in finished


def test_a_jobs_reply_formatting_is_rendered(client, fake_agent):
    fake_agent.add_job(replace(proposed("j-1"), reply="**Title:** Sprint 14\n- Open bugs"))

    page = client.get("/jobs/j-1").text

    assert "<strong>Title:</strong> Sprint 14" in page
    assert "<li>Open bugs</li>" in page
    assert "**Title:**" not in page


def test_the_staging_reply_shows_no_markdown_on_the_job_page(client, fake_agent):
    fake_agent.add_job(replace(proposed("j-1"), reply=STAGING_REPLY))

    page = client.get("/jobs/j-1").text

    assert "<strong>Proposed Sprint Review</strong>" in page
    assert "<li><strong>Title:</strong> Demo Sprint Review</li>" in page
    assert "**" not in page


def test_a_jobs_reply_cannot_add_markup(client, fake_agent):
    hostile = '<script>alert(1)</script> **<img src=x onerror="y">**'
    fake_agent.add_job(replace(proposed("j-1"), reply=hostile))

    page = client.get("/jobs/j-1").text

    assert "<script>alert(1)" not in page and "<img" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_the_jobs_request_is_shown_as_typed(client, fake_agent):
    fake_agent.add_job(replace(proposed("j-1"), text="call it **Sprint 14**"))

    page = client.get("/jobs/j-1").text

    assert "call it **Sprint 14**" in page
