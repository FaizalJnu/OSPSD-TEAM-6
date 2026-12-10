"""Usage counts for the usage page, across every user (extra credit, B9's definitions).

Like ``AgentStore.token_usage_since``, these read every user's rows, so they return
counts only: never a row, a message or a user ID. Days are UTC.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import Engine, distinct, func, select
from sqlalchemy.orm import Session

from meeting_prep.db.tables.agent import (
    AgentRun,
    ApprovalRow,
    Conversation,
    ConversationMessage,
    ProposalRow,
)

DAYS = 14
ACTIVE_WINDOW = timedelta(minutes=5)


@dataclass(frozen=True)
class DayUsage:
    day: date
    conversations: int
    people: int


@dataclass(frozen=True)
class UsageStats:
    days: list[DayUsage]
    requests: int
    approved_requests: int
    active_now: int
    people: int
    returning_people: int

    @property
    def approved_percent(self) -> float | None:
        if not self.requests:
            return None
        return round(100 * self.approved_requests / self.requests, 1)

    def body(self) -> dict[str, object]:
        return {
            "days": [
                {"day": d.day.isoformat(), "conversations": d.conversations, "people": d.people}
                for d in self.days
            ],
            "requests": self.requests,
            "approved_requests": self.approved_requests,
            "approved_percent": self.approved_percent,
            "active_now": self.active_now,
            "people": self.people,
            "returning_people": self.returning_people,
            "active_window_minutes": int(ACTIVE_WINDOW.total_seconds() // 60),
        }


def usage_stats(engine: Engine, now: datetime) -> UsageStats:
    first = now.astimezone(UTC).date() - timedelta(days=DAYS - 1)
    since = datetime.combine(first, datetime.min.time(), UTC)
    with Session(engine) as session:
        started = session.scalars(
            select(Conversation.created_at).where(Conversation.created_at >= since)
        )
        conversations: dict[date, int] = {}
        for moment in started:
            day = _utc(moment).date()
            conversations[day] = conversations.get(day, 0) + 1

        sent = session.execute(
            select(ConversationMessage.created_at, ConversationMessage.user_id).where(
                ConversationMessage.role == "user", ConversationMessage.created_at >= since
            )
        )
        people: dict[date, set[str]] = {}
        active: set[str] = set()
        for moment, user in sent:
            at = _utc(moment)
            people.setdefault(at.date(), set()).add(user)
            if at >= now - ACTIVE_WINDOW:
                active.add(user)

        requests = session.scalar(select(func.count()).select_from(AgentRun)) or 0
        approved = (
            session.scalar(
                select(func.count(distinct(ProposalRow.run_id)))
                .join(ApprovalRow, ApprovalRow.proposal_id == ProposalRow.id)
                .where(ProposalRow.run_id.is_not(None))
            )
            or 0
        )

        run_days: dict[str, set[date]] = {}
        for moment, user in session.execute(select(AgentRun.started_at, AgentRun.user_id)):
            run_days.setdefault(user, set()).add(_utc(moment).date())

    days = [first + timedelta(days=offset) for offset in range(DAYS)]
    return UsageStats(
        days=[DayUsage(d, conversations.get(d, 0), len(people.get(d, ()))) for d in days],
        requests=requests,
        approved_requests=approved,
        active_now=len(active),
        people=len(run_days),
        returning_people=sum(1 for seen in run_days.values() if len(seen) >= 2),
    )


def _utc(moment: datetime) -> datetime:
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)
