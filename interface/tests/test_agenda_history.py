"""People can recover their saved agenda links from the menu after closing chat."""

import httpx2 as httpx

from meeting_interface.documents_client import DocumentsError, HttpDocumentsClient, SavedAgenda
from tests.conftest import TOKEN

SAVED = SavedAgenda(
    "/reviews/review.md", "Sprint review", "2026-12-11T15:00:00-05:00", "2026-12-11T15:30:00-05:00"
)


def test_signed_out_visitors_cannot_fetch_history(anon, fake_documents):
    assert "Sign in to see your agendas" in anon.get("/agendas").text
    assert fake_documents.agenda_calls == []


def test_the_menu_recovers_agendas_without_the_old_chat_link(client, fake_documents):
    fake_documents.saved = [SAVED]
    assert 'href="/agendas"' in client.get("/").text
    page = client.get("/agendas").text
    assert "Sprint review" in page
    assert "/agenda?path=/reviews/review.md" in page
    assert "offset=-05%3A00" in page
    assert fake_documents.agenda_calls == [(TOKEN, 0)]


def test_history_handles_empty_and_failed_reads(client, fake_documents):
    assert "No completed meeting agendas" in client.get("/agendas").text
    fake_documents.next_error = DocumentsError("provider_unavailable", "internal detail")
    page = client.get("/agendas").text
    assert "could not be loaded" in page
    assert "internal detail" not in page


def test_older_pages_and_titles_are_safe_to_display(client, fake_documents):
    fake_documents.saved = [SAVED] * 25 + [
        SavedAgenda(SAVED.path, "<script>bad()</script>", SAVED.start, SAVED.end)
    ]
    assert 'href="/agendas?offset=25"' in client.get("/agendas").text
    page = client.get("/agendas?offset=25").text
    assert "&lt;script&gt;" in page and "<script>bad()" not in page


def test_client_sends_the_session_and_pagination_to_the_api():
    seen = []

    def respond(request):
        seen.append(request)
        return httpx.Response(200, json={"agendas": [vars(SAVED)], "next_offset": None})

    http = httpx.Client(base_url="https://api.test", transport=httpx.MockTransport(respond))
    page = HttpDocumentsClient(http).agendas(TOKEN, 25)
    assert page.agendas == [SAVED] and page.next_offset is None
    assert seen[0].url.path == "/v1/documents/agendas"
    assert seen[0].url.params["offset"] == "25"
    assert seen[0].headers["authorization"] == f"Bearer {TOKEN}"
