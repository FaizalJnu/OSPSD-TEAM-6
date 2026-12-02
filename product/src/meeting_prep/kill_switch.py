"""Turn the kill switch on or off, or show it: ``python -m meeting_prep.kill_switch``.

    python -m meeting_prep.kill_switch status
    python -m meeting_prep.kill_switch on --reason "Trello is creating duplicate cards"
    python -m meeting_prep.kill_switch off --reason "Fixed in 1a2b3c4"

While it is on, every service refuses new agent messages, proposal approvals and
executions, and ``POST /v1/review-meetings`` with 503 ``writes_paused``. Reads, run
and proposal status, rejecting a proposal, sign-in and sign-out keep working. The
change takes effect on the next request in every process, with no restart.

Reads DATABASE_URL, the same database the services use. ``--by`` records who made the
change (default: the operating-system user). Exit status: 0 on success, 2 for a
missing setting or an unreadable database. Never prints the database URL.
"""

import argparse
import getpass
import os
import sys
from collections.abc import Callable, Mapping
from datetime import UTC, datetime

from meeting_prep.config import ConfigError, require
from meeting_prep.db import create_engine_for
from meeting_prep.db.control_store import ControlStore, WritesState


def describe(state: WritesState) -> str:
    """One line for the status command and the runbook."""
    if state.changed_at is None:
        return "writes: allowed (the kill switch has never been turned on)"
    when = state.changed_at.replace(tzinfo=state.changed_at.tzinfo or UTC).isoformat()
    if state.paused:
        return f"writes: PAUSED since {when} by {state.changed_by}: {state.reason}"
    return f"writes: allowed since {when} by {state.changed_by}: {state.reason}"


def main(
    argv: list[str] | None = None,
    env: Mapping[str, str] = os.environ,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m meeting_prep.kill_switch",
        description="Pause or allow new agent runs and every provider write.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="show whether writes are paused")
    for name, text in (("on", "pause new runs and writes"), ("off", "allow them again")):
        command = commands.add_parser(name, help=text)
        command.add_argument("--reason", required=True, help="why, for the next operator")
        command.add_argument("--by", default=None, help="who (default: the OS user)")
    args = parser.parse_args(argv)

    try:
        store = ControlStore(create_engine_for(require(env, "DATABASE_URL")))
        if args.command == "status":
            state = store.writes()
        else:
            state = store.set_writes(
                paused=args.command == "on",
                reason=args.reason,
                changed_by=args.by or getpass.getuser(),
                now=now().replace(microsecond=0),
            )
    except (ConfigError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 - a database error may quote the URL
        print(
            f"error: could not read or change the kill switch ({type(error).__name__}). "
            "Check DATABASE_URL and run `python -m meeting_prep.db upgrade`.",
            file=sys.stderr,
        )
        return 2
    print(describe(state))
    return 0


if __name__ == "__main__":
    sys.exit(main())
