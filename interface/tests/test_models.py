"""A run as a proposal's outcome reports it."""

from meeting_interface.models import Run, StepStatus


def test_unknown_step_status_is_unknown_never_ok():
    run = Run.from_json(
        {
            "run_id": "3f9a1c0d7b2e",
            "status": "partial",
            "steps": [{"name": "create_event", "status": "maybe"}],
        }
    )

    assert run.steps[0].status is StepStatus.UNKNOWN
