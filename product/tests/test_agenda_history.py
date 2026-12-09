"""Saved agenda links survive a closed chat and stay scoped to their owner."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from meeting_prep.agent.api_client import ActionOutcome, OutcomeStatus
from meeting_prep.agent.proposals import REVIEW_MEETING, Action
from meeting_prep.api.user_api import build_user_app
from meeting_prep.db import create_engine_for
from meeting_prep.db.agent_store import AgentStore
from tests.test_user_api import NOW, FakeIdentity, bearer, signed_in_token
from tests.test_user_api import setup as setup


def completed(
    store: AgentStore,
    user: str,
    title: str,
    at: datetime = NOW,
    status: OutcomeStatus = "succeeded",
) -> str:
    conversation = store.create_conversation(user, "America/New_York", at)
    action = Action(
        REVIEW_MEETING,
        {
            "title": title,
            "start": "2026-11-25T15:00:00-05:00",
            "end": "2026-11-25T15:30:00-05:00",
            "agenda": ["Open work"],
        },
    )
    proposal = store.create_proposal(user, conversation.id, None, (action,), at)
    store.approve(user, proposal, at)
    path = f"/reviews/{proposal.id}.md"
    store.record_outcomes(
        user,
        proposal.id,
        [ActionOutcome(0, REVIEW_MEETING, status, {"agenda": {"path": path}})],
        at,
    )
    return path


def test_agenda_history_requires_a_session(setup):
    *_, app = setup
    response = TestClient(app).get("/v1/documents/agendas")
    assert response.status_code == 401


@pytest.mark.parametrize("offset", [-1, 10**20])
def test_history_refuses_unbounded_offsets(setup, offset):
    _, identity, _, _, _, app = setup
    token, _ = signed_in_token(identity, "a")
    response = TestClient(app).get(
        "/v1/documents/agendas", params={"offset": offset}, headers=bearer(token)
    )
    assert response.status_code == 400


def test_each_account_recovers_only_its_own_agenda_links(setup):
    _, identity, _, store, _, app = setup
    token_a, user_a = signed_in_token(identity, "a")
    token_b, user_b = signed_in_token(identity, "b")
    path_a = completed(store, user_a, "A's review")
    path_b = completed(store, user_b, "B's review")
    client = TestClient(app)

    response_a = client.get("/v1/documents/agendas", headers=bearer(token_a))
    response_b = client.get("/v1/documents/agendas", headers=bearer(token_b))

    assert response_a.status_code == response_b.status_code == 200
    assert [item["path"] for item in response_a.json()["agendas"]] == [path_a]
    assert [item["path"] for item in response_b.json()["agendas"]] == [path_b]
    assert path_b not in response_a.text and path_a not in response_b.text


def test_pending_and_failed_meetings_are_not_listed_as_saved_agendas(setup):
    _, identity, _, store, _, app = setup
    token, user = signed_in_token(identity, "a")
    completed(store, user, "Failed", status="failed")
    conversation = store.create_conversation(user, "UTC", NOW)
    store.create_proposal(user, conversation.id, None, (), NOW)

    response = TestClient(app).get("/v1/documents/agendas", headers=bearer(token))
    assert response.json() == {"agendas": [], "next_offset": None}


def test_older_agendas_are_reachable_without_saving_every_link(setup):
    _, identity, _, store, _, app = setup
    token, user = signed_in_token(identity, "a")
    for number in range(26):
        completed(store, user, f"Review {number}", NOW - timedelta(minutes=number))
    client = TestClient(app)
    first = client.get("/v1/documents/agendas", headers=bearer(token)).json()
    second = client.get(
        "/v1/documents/agendas", params={"offset": first["next_offset"]}, headers=bearer(token)
    ).json()
    assert len(first["agendas"]) == 25 and len(second["agendas"]) == 1
    assert first["agendas"][0]["title"] == "Review 0"
    assert second["agendas"][0]["title"] == "Review 25"
    assert second["next_offset"] is None


def test_history_survives_rebuilding_the_api_and_refuses_a_signed_out_token(setup):
    url, identity, auth, store, providers, _ = setup
    token, user = signed_in_token(identity, "a")
    path = completed(store, user, "Review")
    restarted = build_user_app(auth, FakeIdentity(), AgentStore(create_engine_for(url)), providers)
    client = TestClient(restarted)
    assert (
        client.get("/v1/documents/agendas", headers=bearer(token)).json()["agendas"][0]["path"]
        == path
    )
    client.post("/v1/auth/sign-out", headers=bearer(token))
    assert client.get("/v1/documents/agendas", headers=bearer(token)).status_code == 401
