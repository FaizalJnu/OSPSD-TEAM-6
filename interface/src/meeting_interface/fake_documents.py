"""A stand-in for the API's document route, for tests and FAKE_API=1."""

from meeting_interface.documents_client import DocumentsError


class FakeDocumentsClient:
    def __init__(self) -> None:
        self.files: dict[str, str] = {}
        self.calls: list[tuple[str, str]] = []
        self.next_error: DocumentsError | None = None

    def read(self, token: str, path: str) -> str:
        self.calls.append((token, path))
        if self.next_error is not None:
            error, self.next_error = self.next_error, None
            raise error
        if path not in self.files:
            raise DocumentsError("not_found", "no such document")
        return self.files[path]
