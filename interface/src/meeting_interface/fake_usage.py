"""A stand-in for the API's usage route, for tests and FAKE_API=1."""

from datetime import date, timedelta

from meeting_interface.usage_client import DayUsage, Usage, UsageError

TODAY = date(2026, 12, 7)
DEMO = Usage(
    days=[
        DayUsage(TODAY - timedelta(days=13 - i), count, min(count, 3))
        for i, count in enumerate([0, 1, 0, 2, 3, 1, 4, 2, 5, 3, 6, 4, 2, 3])
    ],
    requests=48,
    approved_requests=14,
    approved_percent=29.2,
    active_now=2,
    people=9,
    returning_people=4,
)


class FakeUsageClient:
    def __init__(self) -> None:
        self.usage = DEMO
        self.calls: list[str] = []
        self.next_error: UsageError | None = None

    def stats(self, token: str) -> Usage:
        self.calls.append(token)
        if self.next_error is not None:
            error, self.next_error = self.next_error, None
            raise error
        return self.usage
