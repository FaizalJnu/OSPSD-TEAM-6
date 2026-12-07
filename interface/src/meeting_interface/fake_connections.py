"""A stand-in for the API's connection routes, for tests and FAKE_API=1."""

from meeting_interface.connections_client import Connection, ConnectionsError, Named, Provider

BOARDS = [Named("b" * 24, "Team 6 board")]
LISTS = {"b" * 24: [Named("l" * 24, "To do"), Named("m" * 24, "Reviews")]}


class FakeConnectionsClient:
    def __init__(self) -> None:
        self.connections: dict[str, Connection] = {}
        self.calls: list[tuple[str, str, str]] = []  # (operation, token, argument)
        self.next_error: ConnectionsError | None = None

    def summaries(self, token: str) -> list[Connection]:
        self._record("summaries", token, "")
        return list(self.connections.values())

    def start(self, token: str, provider: Provider) -> str:
        self._record("start", token, provider)
        account = "demo@example.com" if provider == "google_calendar" else "demo-trello"
        self.connections[provider] = Connection(provider, account, "connected")
        return f"/connections?connected={provider}"  # stands in for the consent page

    def disconnect(self, token: str, provider: Provider) -> None:
        self._record("disconnect", token, provider)
        self.connections.pop(provider, None)

    def boards(self, token: str) -> list[Named]:
        self._record("boards", token, "")
        return BOARDS

    def lists(self, token: str, board_id: str) -> list[Named]:
        self._record("lists", token, board_id)
        return LISTS.get(board_id, [])

    def choose_list(self, token: str, board_id: str, list_id: str) -> None:
        self._record("choose_list", token, f"{board_id}/{list_id}")
        chosen = next(item for item in LISTS[board_id] if item.id == list_id)
        old = self.connections["trello"]
        board = next(item for item in BOARDS if item.id == board_id)
        settings = {
            "board_id": board_id,
            "list_id": list_id,
            "list_name": chosen.name,
            "board_name": board.name,
        }
        self.connections["trello"] = Connection(old.provider, old.account, old.status, settings)

    def _record(self, operation: str, token: str, argument: str) -> None:
        self.calls.append((operation, token, argument))
        if self.next_error is not None:
            error, self.next_error = self.next_error, None
            raise error
