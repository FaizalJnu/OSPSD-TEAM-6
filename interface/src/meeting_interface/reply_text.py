"""Agent replies shown with their formatting, never as literal Markdown (#217).

The model writes Markdown such as **Title:** and "- item". This turns a small part of
it into HTML: paragraphs and line breaks, bulleted and numbered lists, headings (shown
as a bold line), bold, italics, inline code, and https links. An image is never shown:
![alt](https://...) becomes a link labelled with its alt text. Everything else stays
as the text the model wrote.

The reply is model output, so it is untrusted. Every character is HTML-escaped first;
the only tags in the result are the ones this module writes, and a link's address must
start with https://. The person's own messages are shown exactly as typed.
"""

import re

from markupsafe import Markup, escape

_BULLET = re.compile(r"^\s*[-*+•]\s+(.*)$")
_NUMBERED = re.compile(r"^\s*\d{1,3}[.)]\s+(.*)$")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_CODE = re.compile(r"`([^`\n]+)`")
# Matched on escaped text, so an & in the address is already &amp;. A link ends before
# trailing punctuation: "see https://example.com." links without the full stop.
_URL = r"https://[^\s<>\"'`]*[^\s<>\"'`.,;:!?)\]]"
# A leading ! (image syntax) is dropped, so an image is only ever a link (#229).
_LABELLED_LINK = re.compile(r"!?\[([^\[\]\n]+)\]\((" + _URL + r")\)")
_BARE_LINK = re.compile(r"(?<![\"=>])(" + _URL + r")")
_BOLD = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*|__(?=\S)(.+?)(?<=\S)__")
# Single asterisks only: underscores appear inside names such as review_meeting.
_ITALIC = re.compile(r"(?<![*\w])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![*\w])")


def render_reply(text: str | None) -> Markup:
    """The reply as safe HTML: <p>, <ul>, <ol>, <li>, <strong>, <em>, <code>, <a>."""
    if not text:
        return Markup("")
    blocks: list[str] = []
    paragraph: list[str] = []
    items: list[str] = []
    list_tag = ""

    def end_paragraph() -> None:
        if paragraph:
            blocks.append("<p>" + "<br>".join(paragraph) + "</p>")
            paragraph.clear()

    def end_list() -> None:
        nonlocal list_tag
        if items:
            blocks.append(
                f"<{list_tag}>" + "".join(f"<li>{i}</li>" for i in items) + f"</{list_tag}>"
            )
            items.clear()
        list_tag = ""

    # \x00 marks set-aside links in _styled, so the reply itself may not contain one.
    # A lone \r (an old line ending) breaks a line too (#229).
    lines = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    for line in lines.split("\n"):
        bullet = _BULLET.match(line)
        item = bullet or _NUMBERED.match(line)
        heading = _HEADING.match(line)
        if item:
            tag = "ul" if bullet else "ol"
            end_paragraph()
            if list_tag and list_tag != tag:
                end_list()
            list_tag = tag
            items.append(_inline(item.group(1)))
        elif heading:
            end_paragraph()
            end_list()
            blocks.append(f"<p><strong>{_inline(heading.group(1))}</strong></p>")
        elif not line.strip():
            end_paragraph()
            end_list()
        else:
            end_list()
            paragraph.append(_inline(line.strip()))
    end_paragraph()
    end_list()
    return Markup("".join(blocks))


def _inline(text: str) -> str:
    """One line, escaped, with code spans kept apart from the other rules."""
    parts = _CODE.split(text)
    out: list[str] = []
    for index, part in enumerate(parts):
        if index % 2:
            out.append(f"<code>{escape(part)}</code>")
        else:
            out.append(_styled(str(escape(part))))
    return "".join(out)


def _styled(escaped: str) -> str:
    links: list[str] = []

    def keep(html: str) -> str:
        # Links are set aside so bold and italics never reach inside an address.
        links.append(html)
        return f"\x00{len(links) - 1}\x00"

    escaped = _LABELLED_LINK.sub(
        lambda m: keep(f'<a href="{m.group(2)}" target="_blank" rel="noopener">{m.group(1)}</a>'),
        escaped,
    )
    escaped = _BARE_LINK.sub(
        lambda m: keep(f'<a href="{m.group(1)}" target="_blank" rel="noopener">{m.group(1)}</a>'),
        escaped,
    )
    escaped = _BOLD.sub(lambda m: f"<strong>{m.group(1) or m.group(2)}</strong>", escaped)
    escaped = _ITALIC.sub(r"<em>\1</em>", escaped)
    return re.sub("\x00(\\d+)\x00", lambda m: links[int(m.group(1))], escaped)
