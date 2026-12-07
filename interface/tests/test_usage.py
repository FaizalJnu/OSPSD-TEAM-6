"""The usage page: conversations over time, approved requests and people active now."""

import httpx2 as httpx
from markupsafe import escape

from meeting_interface.messages import connection_help
from meeting_interface.usage_client import HttpUsageClient, Usage, UsageError
from tests.conftest import TOKEN

BODY = {
    "days": [
        {"day": "2026-12-06", "conversations": 0, "people": 0},
        {"day": "2026-12-07", "conversations": 4, "people": 2},
    ],
    "requests": 8,
    "approved_requests": 2,
    "approved_percent": 25.0,
    "active_now": 3,
    "people": 5,
    "returning_people": 1,
    "active_window_minutes": 5,
}


def test_signed_out_page_asks_to_sign_in_and_calls_nothing(anon, fake_usage):
    page = anon.get("/usage").text

    assert "Sign in to see usage" in page
    assert fake_usage.calls == []


def test_the_page_shows_the_three_numbers(client, fake_usage):
    fake_usage.usage = Usage.from_json(BODY)

    page = client.get("/usage").text

    assert fake_usage.calls == [TOKEN]
    assert 'data-stat="active-now">3<' in page
    assert 'data-stat="approved-percent">25%<' in page
    assert "2 of 8 requests" in page
    assert 'data-stat="people">5<' in page
    assert "1 came back on another day" in page


def test_conversations_per_day_are_drawn_and_tabled(client, fake_usage):
    fake_usage.usage = Usage.from_json(BODY)

    page = client.get("/usage").text

    assert page.count('class="bar"') == 1
    assert "<title>Mon 7 Dec: 4 conversations, 2 people</title>" in page
    assert "<td>Sun 6 Dec</td><td>0</td><td>0</td>" in page


def test_no_requests_yet_says_so(client, fake_usage):
    fake_usage.usage = Usage.from_json(
        {**BODY, "requests": 0, "approved_requests": 0, "approved_percent": None}
    )

    page = client.get("/usage").text

    assert "No requests yet" in page


def test_the_live_count_refreshes_on_its_own(client, fake_usage):
    fake_usage.usage = Usage.from_json(BODY)

    page = client.get("/usage").text
    live = client.get("/usage/live").text

    assert 'hx-get="/usage/live"' in page
    assert 'hx-trigger="every 30s"' in page
    assert 'data-stat="active-now">3<' in live
    assert "<html" not in live


def test_a_failure_says_what_to_do(client, fake_usage):
    fake_usage.next_error = UsageError("api_unreachable", "x")

    page = client.get("/usage").text

    assert str(escape(connection_help("api_unreachable").next_step)) in page


def test_the_menu_links_the_page(client):
    assert 'href="/usage"' in client.get("/").text


def test_client_reads_usage_with_the_bearer_session():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=BODY)

    http = httpx.Client(base_url="https://api.test", transport=httpx.MockTransport(handler))

    usage = HttpUsageClient(http).stats(TOKEN)

    assert seen[0].url.path == "/v1/usage"
    assert seen[0].headers["authorization"] == f"Bearer {TOKEN}"
    assert usage.days[-1].conversations == 4
    assert usage.approved_percent == 25.0


def test_client_turns_bad_replies_into_usage_error():
    http = httpx.Client(
        base_url="https://api.test",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"days": "x"})),
    )

    try:
        HttpUsageClient(http).stats(TOKEN)
    except UsageError as error:
        assert error.code == "bad_response"
    else:
        raise AssertionError("expected UsageError")
