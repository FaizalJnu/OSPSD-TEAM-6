"""Pages serve their scripts locally, and none prepares a meeting with the team's accounts."""

from tests.conftest import FORM


def test_htmx_is_served_locally(client):
    script = client.get("/static/htmx.min.js")

    assert script.status_code == 200
    assert "htmx" in script.text


def test_no_page_runs_a_meeting_with_the_team_accounts(client, anon):
    # The form by hand sent every meeting, even from signed-out visitors, to the
    # team's own Trello, Calendar and storage. Meetings are prepared through the
    # agent, with the signed-in person's own connections.
    for browser in (client, anon):
        assert browser.get("/prepare").status_code == 404
        assert browser.post("/runs", data=FORM).status_code == 404
        assert "/prepare" not in browser.get("/").text
