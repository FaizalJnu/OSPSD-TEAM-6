"""Usage counts for the usage page: across every user, and never a row or a user ID."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from meeting_prep.api.providers import build_user_providers
from meeting_prep.api.sign_in import SessionAuth
from meeting_prep.api.user_api import build_user_app
from meeting_prep.db import create_engine_for, upgrade
from meeting_prep.db.agent_store import AgentStore
from meeting_prep.db.identity_store import IdentityStore
from meeting_prep.db.tables.agent import (
    AgentRun,
    ApprovalRow,
    Conversation,
    ConversationMessage,
    ProposalRow,
)
from meeting_prep.db.usage import usage_stats
from tests.test_user_api import ORIGIN, FakeIdentity, bearer

NOW = datetime(2026, 12, 7, 18, 0, tzinfo=UTC)


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'usage.sqlite'}"
    upgrade(url)
    return create_engine_for(url)


class World:
    def __init__(self, engine) -> None:
        self.engine = engine
        self.count = 0
        self.positions = 0

    def _id(self) -> str:
        self.count += 1
        return f"{self.count:032x}"

    def conversation(self, user: str, at: datetime) -> str:
        conversation_id = self._id()
        with Session(self.engine) as session, session.begin():
            session.add(
                Conversation(id=conversation_id, user_id=user, created_at=at, updated_at=at)
            )
        return conversation_id

    def message(self, user: str, conversation_id: str, at: datetime, role: str = "user") -> None:
        self.positions += 1
        with Session(self.engine) as session, session.begin():
            session.add(
                ConversationMessage(
                    conversation_id=conversation_id,
                    user_id=user,
                    position=self.positions,
                    role=role,
                    content="hi",
                    created_at=at,
                )
            )

    def run(self, user: str, conversation_id: str, at: datetime, *, approved: bool) -> None:
        run_id = self._id()
        with Session(self.engine) as session, session.begin():
            session.add(
                AgentRun(
                    id=run_id,
                    user_id=user,
                    conversation_id=conversation_id,
                    started_at=at,
                    ended_at=at,
                    stop_reason="completed",
                    prompt_version="v1",
                    prompt_tokens=1,
                    completion_tokens=1,
                    model_calls=1,
                    steps=[],
                    policy_decisions=[],
                )
            )
            if approved:
                proposal_id = self._id()
                session.add(
                    ProposalRow(
                        id=proposal_id,
                        user_id=user,
                        conversation_id=conversation_id,
                        run_id=run_id,
                        actions=[],
                        proposal_hash="0" * 64,
                        status="executed",
                        created_at=at,
                        updated_at=at,
                    )
                )
                session.flush()
                session.add(
                    ApprovalRow(
                        id=self._id(),
                        proposal_id=proposal_id,
                        user_id=user,
                        proposal_hash="0" * 64,
                        approved_at=at,
                    )
                )


@pytest.fixture
def world(engine) -> World:
    return World(engine)


def test_an_empty_database_counts_zero(engine):
    stats = usage_stats(engine, NOW)

    assert stats.requests == 0
    assert stats.approved_requests == 0
    assert stats.approved_percent is None
    assert stats.active_now == 0
    assert len(stats.days) == 14
    assert all(day.conversations == 0 and day.people == 0 for day in stats.days)


def test_conversations_and_people_are_counted_per_day(engine, world):
    today, yesterday = NOW - timedelta(hours=1), NOW - timedelta(days=1)
    first = world.conversation("alice", today)
    world.message("alice", first, today)
    world.message("alice", first, today)
    second = world.conversation("bob", today)
    world.message("bob", second, today)
    old = world.conversation("alice", yesterday)
    world.message("alice", old, yesterday)
    world.conversation("carol", NOW - timedelta(days=30))

    days = {day.day.isoformat(): day for day in usage_stats(engine, NOW).days}

    assert (days["2026-12-07"].conversations, days["2026-12-07"].people) == (2, 2)
    assert (days["2026-12-06"].conversations, days["2026-12-06"].people) == (1, 1)
    assert list(days)[0] == "2026-11-24"


def test_share_of_requests_that_ended_in_an_approved_change(engine, world):
    chat = world.conversation("alice", NOW)
    world.run("alice", chat, NOW, approved=True)
    world.run("alice", chat, NOW, approved=False)
    world.run("alice", chat, NOW, approved=False)
    world.run("bob", world.conversation("bob", NOW), NOW, approved=False)

    stats = usage_stats(engine, NOW)

    assert (stats.requests, stats.approved_requests, stats.approved_percent) == (4, 1, 25.0)


def test_active_now_counts_people_with_a_message_in_the_last_five_minutes(engine, world):
    chat = world.conversation("alice", NOW)
    world.message("alice", chat, NOW - timedelta(minutes=2))
    world.message("alice", chat, NOW - timedelta(minutes=1))
    world.message("alice", chat, NOW - timedelta(minutes=1), role="assistant")
    late = world.conversation("bob", NOW)
    world.message("bob", late, NOW - timedelta(minutes=6))

    assert usage_stats(engine, NOW).active_now == 1


def test_people_and_returning_people(engine, world):
    chat = world.conversation("alice", NOW)
    world.run("alice", chat, NOW, approved=False)
    world.run("alice", chat, NOW - timedelta(days=2), approved=False)
    world.run("bob", world.conversation("bob", NOW), NOW, approved=False)

    stats = usage_stats(engine, NOW)

    assert (stats.people, stats.returning_people) == (2, 1)


def test_the_route_needs_a_session_and_returns_counts_only(engine, world):
    store = IdentityStore(engine)
    auth = SessionAuth(store, ORIGIN, clock=lambda: NOW)
    app = build_user_app(
        auth,
        FakeIdentity(),
        AgentStore(engine),
        build_user_providers({"USER_PROVIDERS": "fake"}),
    )
    client = TestClient(app, base_url=ORIGIN)
    token = store.issue("alice", "alice@example.org", NOW)
    chat = world.conversation("alice-id", NOW)
    world.message("alice-id", chat, NOW)
    world.run("alice-id", chat, NOW, approved=True)

    refused = client.get("/v1/usage")
    body = client.get("/v1/usage", headers=bearer(token)).json()

    assert refused.status_code == 401
    assert body["requests"] == 1
    assert body["approved_percent"] == 100.0
    assert body["active_now"] == 1
    assert body["days"][-1] == {"day": "2026-12-07", "conversations": 1, "people": 1}
    assert "alice" not in str(body)
