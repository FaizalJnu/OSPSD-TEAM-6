"""Launch-week question counts on an isolated, migrated Postgres schema."""

import json
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest
from sqlalchemy import Connection, text

from meeting_prep.db import create_engine_for, upgrade

pytestmark = pytest.mark.postgres
QUERY = (Path(__file__).parents[1] / "sql" / "launch_week_scenario_2.sql").read_text()
ALL = {str(i): True for i in range(1, 6)}


@pytest.fixture
def cohort(postgres_url: str) -> Iterator[Connection]:
    upgrade(postgres_url)
    engine = create_engine_for(postgres_url)
    try:
        with engine.begin() as db:
            db.exec_driver_sql("""
                INSERT INTO users (id, google_subject, email) VALUES
                ('a','a','a@example.invalid'), ('b','b','b@example.invalid'),
                ('c','c','Staff@example.invalid')
            """)
            db.exec_driver_sql("""
                INSERT INTO conversations (id, user_id, created_at, updated_at)
                SELECT id, id, now(), now() FROM users
            """)
            # Five outside requests. Also include a team member and requests
            # before the window and exactly at its exclusive upper bound.
            db.exec_driver_sql("""
                INSERT INTO agent_runs
                    (id, user_id, conversation_id, started_at, ended_at, stop_reason,
                     prompt_version, prompt_tokens, completion_tokens, model_calls,
                     steps, policy_decisions)
                SELECT i::text, u, u, t, t + interval '10 seconds', 'completed',
                       'v1', 1, 1, 1, '[{"error":null}]', '[]'
                FROM (VALUES (1,'a',0),(2,'b',1),(3,'a',2),(4,'a',3),(5,'a',4),
                             (6,'c',1),(7,'b',-1),(8,'b',7200)) AS runs(i,u,d)
                CROSS JOIN LATERAL (
                    SELECT timestamptz '2026-12-02 05:00 UTC' + d * interval '1 minute' AS t
                ) times
            """)
            db.exec_driver_sql("""
                INSERT INTO messages (user_id, conversation_id, role, position, content, created_at)
                SELECT user_id, conversation_id, role, id::int*2+idx, 'text',
                       started_at + interval '8 seconds'
                FROM agent_runs CROSS JOIN (VALUES ('user',0),('assistant',1)) v(role,idx)
            """)
            yield db
    finally:
        engine.dispose()


def counts(
    db: Connection,
    labels: Mapping[str, object] = ALL,
    excluded: tuple[str, ...] = ("staff@example.invalid",),
) -> tuple[object, ...]:
    db.execute(
        text(
            "SELECT set_config('meeting_prep.review_questions', :labels, true), "
            "set_config('meeting_prep.excluded_emails', :excluded, true)"
        ),
        {"labels": json.dumps(labels), "excluded": json.dumps(excluded)},
    )
    return tuple(db.exec_driver_sql(QUERY).one())[:4]


def test_requires_the_original_cohort_and_all_labels(cohort):
    assert counts(cohort, excluded=()) == ("missing exclusions", None, None, None)
    assert counts(cohort, excluded=("other@example.invalid",))[0] == "check cohort"
    assert counts(cohort, {"1": True}) == ("check labels", None, None, None)
    assert counts(cohort, {**ALL, "unrelated": True})[0] == "check labels"
    assert counts(cohort, {**ALL, "1": "false"})[0] == "check labels"
    assert counts(cohort, dict.fromkeys(ALL, False)) == ("ready", 0, 0, None)
    assert counts(cohort, {**ALL, "1": False}) == ("ready", 4, 4, 100)


def test_counts_the_question_even_when_the_answer_fails(cohort):
    cohort.exec_driver_sql("""UPDATE agent_runs SET steps='[{"error":{}},{"error":null}]'
                              WHERE id='2'""")
    cohort.exec_driver_sql("UPDATE agent_runs SET stop_reason='timeout' WHERE id='3'")
    cohort.exec_driver_sql("UPDATE messages SET content=' ' WHERE position=9")
    cohort.exec_driver_sql("""
        INSERT INTO proposals (id, user_id, conversation_id, run_id, actions, proposal_hash,
                               status, created_at, updated_at)
        VALUES ('p','a','a','5','[]','hash','pending',now(),now())
    """)
    assert counts(cohort) == ("ready", 5, 1, 20)
    cohort.exec_driver_sql("UPDATE agent_runs SET error='failed' WHERE id='1'")
    assert counts(cohort) == ("ready", 5, 0, 0)


def test_refuses_ambiguous_or_missing_turns(cohort):
    cohort.exec_driver_sql("UPDATE agent_runs SET ended_at=started_at+interval '75s' WHERE id='1'")
    assert counts(cohort) == ("ready", 5, 5, 100)  # Concurrent turn belongs to another user.
    cohort.exec_driver_sql("UPDATE agent_runs SET ended_at=started_at+interval '130s' WHERE id='1'")
    assert counts(cohort) == ("check message mapping", None, None, None)
    cohort.exec_driver_sql("UPDATE agent_runs SET ended_at=started_at+interval '10s' WHERE id='1'")
    cohort.exec_driver_sql("DELETE FROM messages WHERE position=2")
    assert counts(cohort) == ("check message mapping", None, None, None)
