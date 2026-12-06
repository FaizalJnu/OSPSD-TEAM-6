"""Delete everything a Milestone 1 run created: the event, the issue, the agenda and the run record.

For runs left behind by a load test, an evaluation or a smoke check that stopped early.
It reads the run record from storage, deletes what the record says the run made, and
lists anything it could not delete. Provider settings come from the environment and
must match the stack the run went to, the same way as the smoke check:

    uv run --env-file .env python scripts/cleanup_run.py <run_id> [<run_id> ...]

Exit code 0 when everything is gone, 1 when something is left (check it by hand), 2
for bad input or settings. No credential, title or provider message is printed.
"""

import argparse
import os
import re
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial

from cloud_storage_api import NotFoundError

from meeting_prep.agenda import agenda_path
from meeting_prep.config import ConfigError, Settings, provider_name
from meeting_prep.factories import Implementations, build_implementations
from meeting_prep.run_record import (
    RUN_ID_LENGTH,
    InvalidRecord,
    RecordedStep,
    RunRecord,
    from_bytes,
    marker,
    record_path,
    to_bytes,
)

_RUN_ID = re.compile(f"[0-9a-f]{{{RUN_ID_LENGTH}}}")


def clean_up(impl: Implementations, run_id: str) -> list[str]:
    """Delete one run's effects. Returns what is left behind, empty when all is gone."""
    path = record_path(run_id)
    try:
        record = from_bytes(impl.storage.download(path), run_id)
    except InvalidRecord:
        return ["run record (unreadable, nothing deleted)"]
    except Exception as error:
        return [f"run record ({type(error).__name__}, nothing deleted)"]

    steps: list[tuple[RecordedStep, str, Callable[[], object]]] = []
    leftovers: list[str] = []
    partners: tuple[tuple[RecordedStep, str, str, Callable[[str], None]], ...] = (
        ("create_event", "event", "calendar", impl.calendar.delete),
        ("create_issue", "issue", "board", impl.tracker.delete_issue),
    )
    for step, name, where, remove in partners:
        found = record.step(step)
        if found.id is not None:
            steps.append((step, name, partial(remove, found.id)))
        elif found.state in ("attempting", "unknown"):
            # It may exist without a recorded ID, so only a person can find it.
            leftovers.append(f"{name} (no ID recorded: search the {where} for {marker(run_id)})")
    if record.step("write_agenda").state != "pending":
        steps.append(("write_agenda", "agenda", partial(_delete_file, impl, record, run_id)))

    gone: list[RecordedStep] = []
    for step, name, delete in steps:
        try:
            delete()
            gone.append(step)
        except Exception as error:
            leftovers.append(f"{name} ({type(error).__name__})")
    try:
        if leftovers:
            # Mark what is already deleted, so a rerun retries only the rest.
            now = datetime.now(UTC)
            for step in gone:
                record = record.with_step(step, "not_applied", now)
            impl.storage.replace(path, to_bytes(record))
        else:
            impl.storage.delete(path)
    except Exception as error:
        leftovers.append(f"run record ({type(error).__name__})")
    return leftovers


def _delete_file(impl: Implementations, record: RunRecord, run_id: str) -> None:
    try:
        impl.storage.delete(agenda_path(record.request, run_id))
    except NotFoundError:
        pass  # never written, or already removed


def main(argv: list[str] | None = None, impl: Implementations | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cleanup_run.py", description="Delete everything a Milestone 1 run created."
    )
    parser.add_argument("run_ids", nargs="+", metavar="run_id")
    args = parser.parse_args(argv)
    bad = [run_id for run_id in args.run_ids if not _RUN_ID.fullmatch(run_id)]
    if bad:
        print(f"error: a run ID is {RUN_ID_LENGTH} lowercase hex characters", file=sys.stderr)
        return 2
    if impl is None:
        try:
            settings = Settings(
                storage_provider=provider_name(os.environ, "STORAGE_PROVIDER"),
                tracker_provider=provider_name(os.environ, "TRACKER_PROVIDER"),
                calendar_provider=provider_name(os.environ, "CALENDAR_PROVIDER"),
                database_url="",
            )
            impl = build_implementations(settings)
        except ConfigError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2

    failed = False
    for run_id in args.run_ids:
        leftovers = clean_up(impl, run_id)
        failed = failed or bool(leftovers)
        print(f"{run_id}: {'left behind: ' + ', '.join(leftovers) if leftovers else 'all removed'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
