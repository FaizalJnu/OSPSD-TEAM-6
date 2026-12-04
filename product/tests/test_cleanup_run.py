"""scripts/cleanup_run.py against runs the app created over the fakes."""

import importlib.util
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import pytest
from fastapi.testclient import TestClient

from meeting_prep.adapters.calendar import EventCalendarAdapter
from meeting_prep.adapters.storage import DocumentStorageAdapter
from meeting_prep.adapters.tracker import IssueTrackerAdapter
from meeting_prep.api.main import build_app
from meeting_prep.factories import Implementations
from meeting_prep.fakes import FakeCalendar, FakeStorage, FakeTracker
from meeting_prep.orchestrator import Orchestrator


def _load(name: str) -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cleanup = _load("cleanup_run")
smoke = _load("smoke_check")


class World:
    def __init__(self) -> None:
        self.calendar = FakeCalendar()
        self.tracker = FakeTracker()
        self.storage = FakeStorage()
        self.impl = Implementations(self.storage, self.tracker, self.calendar)
        app = build_app(
            Orchestrator(
                DocumentStorageAdapter(self.storage),
                IssueTrackerAdapter(self.tracker),
                EventCalendarAdapter(self.calendar),
            ),
            api_key="key",
            commit="abc1234",
            storage_health=lambda: None,
            tracker_health=lambda: None,
        )
        self.client = TestClient(app)

    def create_run(self) -> str:
        body = smoke.smoke_body(datetime.now(UTC), "abc1234")
        response = self.client.post(
            "/v1/review-meetings", json=body, headers={"Authorization": "Bearer key"}
        )
        assert response.status_code == 201, response.text
        run_id = response.json()["run_id"]
        assert isinstance(run_id, str)
        return run_id


def test_a_finished_run_is_removed_completely(capsys):
    world = World()
    run_id = world.create_run()

    assert cleanup.main([run_id], impl=world.impl) == 0

    assert world.storage.list_files("/") == []
    assert world.tracker.list_issues(limit=10) == []
    assert "delete" in world.calendar.operations_called()
    assert f"{run_id}: all removed" in capsys.readouterr().out


def test_a_failed_delete_is_listed_and_the_record_kept_for_a_rerun(capsys):
    world = World()
    run_id = world.create_run()
    world.calendar.failures.fail_next("delete", RuntimeError("down"))

    assert cleanup.main([run_id], impl=world.impl) == 1
    assert "event (RuntimeError)" in capsys.readouterr().out
    assert world.storage.download(f"/review-runs/{run_id}.json")

    assert cleanup.main([run_id], impl=world.impl) == 0
    assert world.storage.list_files("/") == []


def test_a_missing_record_deletes_nothing_and_fails(capsys):
    world = World()

    assert cleanup.main(["0123456789ab"], impl=world.impl) == 1
    assert "nothing deleted" in capsys.readouterr().out


@pytest.mark.parametrize("run_id", ["short", "0123456789AB", "0123456789abc"])
def test_a_bad_run_id_is_refused_before_any_call(run_id):
    world = World()

    assert cleanup.main([run_id], impl=world.impl) == 2
    assert world.storage.operations_called() == []
