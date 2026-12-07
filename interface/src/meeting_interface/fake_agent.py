"""A stand-in for the agent service, for tests and for trying the chat locally.

With nothing scripted, a word in the message picks the outcome, so a person can see
each case by hand: "prep" proposes a review meeting, "fail" proposes one whose
execution fails, "busy" is rate limited, and "stop" ends the run on a limit.

Jobs work the same way. With ``advance_jobs`` on (FAKE_API=1), each read moves a job
one step: queued, running, then its end, picked by the same words.
"""

from dataclasses import replace
from datetime import UTC, datetime

from meeting_interface.agent_client import AgentError
from meeting_interface.agent_models import (
    Action,
    ChatLine,
    Conversation,
    Job,
    JobError,
    JobPage,
    JobProposal,
    MessageReply,
    Outcome,
    OutcomeStatus,
    Proposal,
)

REVIEW = Action(
    kind="create_review_meeting",
    operation="POST /v1/review-meetings",
    arguments={
        "title": "Sprint review",
        "start": "2026-11-27T15:00:00-05:00",
        "end": "2026-11-27T15:30:00-05:00",
        "agenda": ["Open bugs", "Release go or no-go"],
    },
)

DEMO_AGENDA = "/meetings/2026-11-27-sprint-review-3f9a1c0d7b2e.md"
# The demo agenda, in the shape the API service writes (product/src/meeting_prep/agenda.py).
DEMO_AGENDA_TEXT = (
    "# Review: Sprint review\n\n"
    "- When: 2026-11-27T20:00:00Z to 2026-11-27T20:30:00Z\n"
    "- Calendar event: demo-event\n"
    "- Tracker issue: 6b10b98b86c2342909a33180\n"
    "- Run: 3f9a1c0d7b2e\n\n"
    "## Agenda\n\n"
    "1. Open bugs\n"
    "2. Release go or no-go\n"
)
DEMO_RUN = {
    "status": "completed",
    "run_id": "3f9a1c0d7b2e",
    "issue": {"id": "6b10b98b86c2342909a33180"},
    "event": {
        "id": "demo-event",
        # The API answers in UTC, as the real one does (#219).
        "start": "2026-11-27T20:00:00Z",
        "end": "2026-11-27T20:30:00Z",
    },
    "agenda": {"path": DEMO_AGENDA},
}


def _now() -> str:
    """Jobs carry the real time, so the home page counts a new one as today's."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def proposal(proposal_id: str = "p-1", status: str = "pending", **changes: object) -> Proposal:
    fields: dict[str, object] = {
        "id": proposal_id,
        "status": status,
        "proposal_hash": f"hash-{proposal_id}",
        "actions": [REVIEW],
    }
    return Proposal(**{**fields, **changes})  # type: ignore[arg-type]


class FakeAgentClient:
    def __init__(self) -> None:
        self.started: list[str] = []
        self.sent: list[tuple[str, str]] = []
        self.approvals: list[tuple[str, str]] = []
        self.rejections: list[str] = []
        self.next_reply: MessageReply | None = None
        self.next_error: AgentError | None = None
        self.next_proposal: Proposal | None = None
        self._proposals: dict[str, Proposal] = {}
        self._made = 0
        self.tokens: list[str] = []
        self.history: dict[str, list[ChatLine]] = {}
        self._pending: dict[str, Proposal] = {}
        self.jobs: dict[str, Job] = {}
        self.submitted: list[tuple[str, str, str]] = []
        self.cancelled: list[str] = []
        self.advance_jobs = False
        self._job_keys: dict[str, tuple[str, str, str]] = {}

    def as_user(self, token: str) -> "FakeAgentClient":
        self.tokens.append(token)
        return self

    def start_conversation(self, time_zone: str) -> Conversation:
        self.started.append(time_zone)
        conversation_id = f"c-{len(self.started)}"
        self.history[conversation_id] = []
        return Conversation(conversation_id, time_zone, [], None)

    def get_conversation(self, conversation_id: str) -> Conversation:
        self._raise_if_scripted()
        if conversation_id not in self.history:
            raise AgentError("not_found", "no such conversation")
        lines = list(self.history[conversation_id])
        return Conversation(conversation_id, "UTC", lines, self._pending.get(conversation_id))

    def send_message(self, conversation_id: str, text: str) -> MessageReply:
        self.sent.append((conversation_id, text))
        self._raise_if_scripted()
        reply = self.next_reply if self.next_reply is not None else self._demo(text.lower())
        lines = self.history.setdefault(conversation_id, [])
        lines.append(ChatLine("user", text))
        if reply.text:
            lines.append(ChatLine("assistant", reply.text))
        if reply.proposal is not None:
            reply = self._propose(conversation_id, reply, reply.proposal)
        return reply

    def _propose(self, conversation_id: str, reply: MessageReply, new: Proposal) -> MessageReply:
        """Like the agent service: a new proposal replaces the conversation's pending one."""
        earlier = self._pending.get(conversation_id)
        if earlier is not None and earlier.id != new.id:
            self._proposals[earlier.id] = replace(earlier, status="superseded")
            if new.supersedes is None:
                new = replace(new, supersedes=earlier.id)
                reply = replace(reply, proposal=new)
        self._pending[conversation_id] = new
        return reply

    def get_proposal(self, proposal_id: str) -> Proposal:
        self._raise_if_scripted()
        return self._proposals.get(proposal_id) or proposal(proposal_id)

    def approve(self, proposal_id: str, proposal_hash: str) -> Proposal:
        self.approvals.append((proposal_id, proposal_hash))
        self._raise_if_scripted()
        if self.next_proposal is not None:
            return self.next_proposal
        current = self._proposals.get(proposal_id) or proposal(proposal_id)
        if proposal_hash != current.proposal_hash:
            raise AgentError("stale_proposal", "The proposal changed since you saw it.")
        if proposal_id.startswith("fail"):
            raise AgentError(
                "execution_failed",
                "The meeting could not be prepared. It may have been partly applied.",
                may_have_applied=True,
            )
        done = Outcome(0, REVIEW.kind, OutcomeStatus.SUCCEEDED, DEMO_RUN)
        return self._decided(proposal(proposal_id, "executed", outcomes=[done]))

    def reject(self, proposal_id: str) -> Proposal:
        self.rejections.append(proposal_id)
        self._raise_if_scripted()
        if self.next_proposal is not None:
            return self.next_proposal
        return self._decided(proposal(proposal_id, "rejected"))

    def _decided(self, decided: Proposal) -> Proposal:
        """Like the agent service: a job shows its proposal's live status once decided."""
        self._proposals[decided.id] = decided
        for job_id, job in self.jobs.items():
            if job.proposal is not None and job.proposal.id == decided.id:
                moved = replace(job.proposal, status=decided.status)
                self.jobs[job_id] = replace(job, proposal=moved)
        return decided

    def submit_job(self, text: str, time_zone: str, idempotency_key: str) -> Job:
        self.submitted.append((text, time_zone, idempotency_key))
        self._raise_if_scripted()
        earlier = self._job_keys.get(idempotency_key)
        if earlier is not None:
            job_id, earlier_text, earlier_zone = earlier
            if (earlier_text, earlier_zone) != (text, time_zone):
                raise AgentError("idempotency_conflict", "This key was used for another request.")
            return self.jobs[job_id]
        job = Job(
            id=f"j-{len(self.jobs) + 1}",
            status="queued",
            text=text,
            time_zone=time_zone,
            conversation_id=None,
            proposal=None,
            reply=None,
            error=None,
            created_at=_now(),
        )
        self.jobs[job.id] = job
        self._job_keys[idempotency_key] = (job.id, text, time_zone)
        return job

    def list_jobs(self, limit: int = 20) -> JobPage:
        self._raise_if_scripted()
        jobs = [self._advanced(job_id) for job_id in list(self.jobs)]
        return JobPage(list(reversed(jobs))[:limit], None)

    def get_job(self, job_id: str) -> Job:
        self._raise_if_scripted()
        if job_id not in self.jobs:
            raise AgentError("not_found", "no such job")
        return self._advanced(job_id)

    def cancel_job(self, job_id: str) -> Job:
        self.cancelled.append(job_id)
        self._raise_if_scripted()
        if job_id not in self.jobs:
            raise AgentError("not_found", "no such job")
        job = self.jobs[job_id]
        if job.active:
            job = replace(job, status="cancelled", finished_at=_now())
            self.jobs[job_id] = job
        return job

    def add_job(self, job: Job, full: Proposal | None = None) -> Job:
        """Script a job in any state, and register its proposal (``full``, if given)."""
        self.jobs[job.id] = job
        if full is not None:
            self._proposals[full.id] = full
        elif job.proposal is not None and job.proposal.id not in self._proposals:
            self._proposals[job.proposal.id] = proposal(
                job.proposal.id, job.proposal.status, proposal_hash=job.proposal.proposal_hash
            )
        return job

    def _advanced(self, job_id: str) -> Job:
        job = self.jobs[job_id]
        if not self.advance_jobs or not job.active:
            return job
        if job.status == "queued":
            job = replace(job, status="running", started_at=_now())
        else:
            job = self._finished(job)
        self.jobs[job_id] = job
        return job

    def _finished(self, job: Job) -> Job:
        text = job.text.lower()
        done = replace(job, finished_at=_now(), conversation_id="c-job")
        if "stop" in text:
            return replace(done, status="failed", error=JobError("timeout", "The run timed out."))
        if "prep" in text or "fail" in text:
            made = proposal(f"{'fail' if 'fail' in text else 'p'}-{job.id}")
            self._proposals[made.id] = made
            return replace(
                done,
                status="proposed",
                reply="Here is what I would create. Approve it to go ahead.",
                proposal=JobProposal(made.id, made.proposal_hash, made.status),
            )
        return replace(
            done, status="needs_input", reply="Which review do you mean: Sprint 12 or Sprint 13?"
        )

    def _raise_if_scripted(self) -> None:
        if self.next_error is not None:
            raise self.next_error

    def _demo(self, text: str) -> MessageReply:
        if "busy" in text:
            raise AgentError("busy", "The agent is busy.", retry_after=30)
        if "stop" in text:
            return MessageReply(None, "token_limit", "r-demo", None, None)
        if "prep" in text or "fail" in text:
            # Each proposal gets its own ID, so asking again replaces the earlier one.
            self._made += 1
            made = proposal(f"{'fail' if 'fail' in text else 'p'}-{self._made}")
            self._proposals[made.id] = made
            return MessageReply(
                "Here is what I would create. Approve it to go ahead.",
                "completed",
                "r-demo",
                made,
                None,
            )
        return MessageReply(
            "I can prepare a review meeting. Tell me which one.", "completed", "r-demo", None, None
        )
