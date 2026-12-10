"""Agent replies keep their formatting and never carry markup of their own (#217)."""

import pytest

from meeting_interface.reply_text import render_reply


def test_bold_label_is_rendered_not_shown_as_asterisks():
    html = render_reply("**Title:** Team5 Launch Review Test")

    assert html == "<p><strong>Title:</strong> Team5 Launch Review Test</p>"


def test_lines_of_one_paragraph_keep_their_breaks():
    html = render_reply("**Title:** Sprint 14\n**When:** Dec 8, 4:00 PM")

    assert html == (
        "<p><strong>Title:</strong> Sprint 14<br><strong>When:</strong> Dec 8, 4:00 PM</p>"
    )


def test_blank_line_starts_a_new_paragraph():
    assert render_reply("First.\n\nSecond.") == "<p>First.</p><p>Second.</p>"


def test_bullets_become_a_list():
    html = render_reply("Agenda:\n- Open bugs\n* Release go or no-go")

    assert html == "<p>Agenda:</p><ul><li>Open bugs</li><li>Release go or no-go</li></ul>"


def test_numbers_become_an_ordered_list():
    html = render_reply("1. Open bugs\n2) Demo")

    assert html == "<ol><li>Open bugs</li><li>Demo</li></ol>"


def test_a_change_of_list_kind_closes_the_first_list():
    html = render_reply("- a\n1. b")

    assert html == "<ul><li>a</li></ul><ol><li>b</li></ol>"


def test_heading_is_a_bold_line_not_a_page_heading():
    assert render_reply("### Proposed meeting") == "<p><strong>Proposed meeting</strong></p>"


def test_italics_and_inline_code():
    html = render_reply("An *optional* item for `review_meeting`")

    assert html == "<p>An <em>optional</em> item for <code>review_meeting</code></p>"


def test_underscores_inside_names_stay_as_written():
    assert render_reply("Use list_upcoming_events and my_board") == (
        "<p>Use list_upcoming_events and my_board</p>"
    )


def test_markdown_inside_code_is_left_alone():
    assert render_reply("`**not bold**`") == "<p><code>**not bold**</code></p>"


def test_https_address_becomes_a_link_without_the_full_stop():
    html = render_reply("Calendar: https://calendar.google.com/calendar/r/day/2026/12/8.")

    assert html == (
        '<p>Calendar: <a href="https://calendar.google.com/calendar/r/day/2026/12/8" '
        'target="_blank" rel="noopener">https://calendar.google.com/calendar/r/day/2026/12/8</a>'
        ".</p>"
    )


def test_labelled_link():
    html = render_reply("[the card](https://trello.com/c/abc)")

    assert html == (
        '<p><a href="https://trello.com/c/abc" target="_blank" rel="noopener">the card</a></p>'
    )


def test_bold_never_reaches_inside_an_address():
    html = render_reply("https://example.com/a**b**c")

    assert "<strong>" not in html
    assert 'href="https://example.com/a**b**c"' in html


@pytest.mark.parametrize(
    "text",
    [
        "[click](javascript:alert(1))",
        "[click](http://example.com)",
        "[click](data:text/html,hi)",
        "see http://example.com",
    ],
)
def test_only_https_addresses_are_linked(text):
    assert "<a " not in render_reply(text)


def test_html_in_the_reply_is_escaped():
    html = render_reply('<script>alert(1)</script> <img src=x onerror="y">')

    assert "<script>" not in html and "<img" not in html
    assert "&lt;script&gt;" in html


def test_a_quote_cannot_leave_a_link_address():
    html = render_reply('https://example.com/"onmouseover="alert(1)')

    assert 'onmouseover="' not in html


def test_html_inside_bold_and_list_items_is_escaped():
    html = render_reply("**<b>x</b>**\n- <i>y</i>")

    assert "<b>" not in html and "<i>" not in html
    assert "<strong>&lt;b&gt;x&lt;/b&gt;</strong>" in html


def test_the_link_marker_character_cannot_be_smuggled_in():
    html = render_reply("a\x000\x00b https://example.com")

    assert "\x00" not in html
    assert html.startswith("<p>a0b ")


def test_nothing_to_show():
    assert render_reply(None) == ""
    assert render_reply("") == ""


# The proposal reply from staging in #229, as the agent wrote it.
STAGING_REPLY = (
    "**Proposed Sprint Review**\n"
    "\n"
    "- **Title:** Demo Sprint Review\n"
    "- **When:** Tue 8 Dec 2026, 16:00 to 17:00 (America/New_York)\n"
    "- **Agenda:** Open bugs, *release* check, `review_meeting` demo\n"
    "\n"
    "1. Review the card below.\n"
    "2. Approve it to create the meeting."
)


def test_the_staging_proposal_reply_shows_no_markdown_symbols():
    html = render_reply(STAGING_REPLY)

    assert html == (
        "<p><strong>Proposed Sprint Review</strong></p>"
        "<ul><li><strong>Title:</strong> Demo Sprint Review</li>"
        "<li><strong>When:</strong> Tue 8 Dec 2026, 16:00 to 17:00 (America/New_York)</li>"
        "<li><strong>Agenda:</strong> Open bugs, <em>release</em> check, "
        "<code>review_meeting</code> demo</li></ul>"
        "<ol><li>Review the card below.</li><li>Approve it to create the meeting.</li></ol>"
    )
    assert "*" not in html and "`" not in html


def test_lone_carriage_returns_still_break_lines():
    assert render_reply("- a\r- b") == "<ul><li>a</li><li>b</li></ul>"
    assert render_reply("one\rtwo") == "<p>one<br>two</p>"


def test_image_syntax_is_never_an_image():
    html = render_reply("![logo](https://example.com/a.png) and ![x](javascript:y)")

    assert "<img" not in html
    assert html == (
        '<p><a href="https://example.com/a.png" target="_blank" rel="noopener">logo</a>'
        " and ![x](javascript:y)</p>"
    )
