"""Deployment settings control admission without bypassing the provider quota."""

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from meeting_prep.agent import app as agent_app
from meeting_prep.agent.budget import BudgetLimits, TokenBudget
from meeting_prep.agent.model import GroqModel, RateLimit, ScriptedModel
from meeting_prep.config import ConfigError
from meeting_prep.db import upgrade
from tests.test_agent_app import NOW

NAMES = (
    "AGENT_TOKENS_PER_MINUTE",
    "AGENT_TOKENS_PER_DAY",
    "AGENT_PROVIDER_TOKENS_PER_MINUTE",
)
ROOMY = dict(zip(NAMES, ("20000", "300000", "30000"), strict=True))


def test_omitted_or_blank_settings_keep_the_existing_budget():
    assert BudgetLimits.from_env({}) == BudgetLimits()
    assert BudgetLimits.from_env(dict.fromkeys(NAMES, "  ")) == BudgetLimits()


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("value", ["not-a-quota", "0", "-1", "1.5"])
def test_invalid_settings_name_the_variable_without_echoing_its_value(name, value):
    with pytest.raises(ConfigError) as raised:
        BudgetLimits.from_env({**ROOMY, name: value})

    assert str(raised.value) == f"{name} must be a positive integer"


@pytest.mark.parametrize(
    ("env", "name"),
    [
        ({**ROOMY, "AGENT_TOKENS_PER_MINUTE": "5000"}, "AGENT_TOKENS_PER_MINUTE"),
        ({**ROOMY, "AGENT_TOKENS_PER_DAY": "5000"}, "AGENT_TOKENS_PER_DAY"),
        ({**ROOMY, "AGENT_PROVIDER_TOKENS_PER_MINUTE": "19000"}, "AGENT_TOKENS_PER_MINUTE"),
    ],
)
def test_a_run_must_fit_the_budget_and_the_budget_must_fit_the_provider(env, name):
    with pytest.raises(ConfigError, match=name):
        BudgetLimits.from_env(env)


def test_an_explicit_run_cap_is_used_for_the_reservation():
    limits = BudgetLimits.from_env(ROOMY, tokens_per_run=4000)

    assert limits == BudgetLimits(20_000, 300_000, 30_000, 4000)


def test_provider_feedback_still_blocks_a_larger_configured_budget():
    budget = TokenBudget(BudgetLimits.from_env(ROOMY))
    budget.observe(NOW, RateLimit(15_000, 30))

    assert budget.retry_after(NOW, []) == 30


def test_the_live_factory_uses_configured_limits_and_admits_three_full_sized_turns(
    tmp_path, monkeypatch
):
    url = f"sqlite:///{tmp_path / 'agent.sqlite3'}"
    upgrade(url)
    for name in NAMES:
        monkeypatch.setenv(name, ROOMY[name])
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("PUBLIC_ORIGIN", "https://meeting.example.org")
    monkeypatch.setenv("MEETING_API_URL", "https://meeting.example.org")
    monkeypatch.delenv("JOB_GRANT_KEY", raising=False)
    response = ScriptedModel.answer("Ready.", prompt=4000, completion=500)
    model = ScriptedModel([response, response, response])
    monkeypatch.setattr(GroqModel, "from_env", lambda: model)
    captured = []
    create_app = agent_app.create_app

    def capture(service, **kwargs):
        captured.append(service)
        service.now = lambda: NOW
        return create_app(service, **kwargs)

    monkeypatch.setattr(agent_app, "create_app", capture)
    app = agent_app.create_live_app()
    app.dependency_overrides[agent_app.current_user] = lambda: "user-a"
    client = TestClient(app)
    conversation = client.post("/v1/conversations", json={"time_zone": "UTC"}).json()["id"]

    responses = [
        client.post(f"/v1/conversations/{conversation}/messages", json={"text": f"Turn {i}"})
        for i in range(3)
    ]

    assert [response.status_code for response in responses] == [200, 200, 200]
    assert len(model.calls) == 3
    assert captured[0].budget.limits == BudgetLimits(20_000, 300_000, 30_000, 6000)
    assert captured[0].limits.max_total_tokens == 6000
    # This same second turn cannot fit the old 7,000 token minute budget.
    assert (
        TokenBudget(replace(captured[0].budget.limits, tokens_per_minute=7000)).retry_after(
            NOW, [(NOW, 4500)]
        )
        is not None
    )
