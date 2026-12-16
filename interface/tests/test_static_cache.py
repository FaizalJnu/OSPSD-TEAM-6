"""Static files are linked with their content hash, so a deploy never serves old styles.

Pages link /static/<file>?v=<hash>. That exact URL may be cached for a year; any
other request for a static file must be revalidated. Pages themselves are never
stored, so a browser never reuses one that names old file versions.
"""

import hashlib
import re
from pathlib import Path

import pytest

from meeting_interface import app as app_module
from meeting_interface.static_files import IMMUTABLE, StaticVersions, file_hash
from tests.conftest import ORIGIN
from tests.test_jobs import job

STATIC = Path(app_module.__file__).parent / "static"
TEMPLATES = Path(app_module.__file__).parent / "templates"
LINK = re.compile(r'(?:href|src)="([^"]*/static/[^"]*)"')
VERSIONED = re.compile(r"/static/([^?\"]+)\?v=([0-9a-f]{10})")
PAGES = ["/", "/chat", "/jobs", "/jobs/j-1", "/connections", "/agenda?path=/a.md"]


@pytest.fixture(params=["signed in", "signed out"])
def browser(request, client, anon, fake_agent):
    fake_agent.add_job(job("j-1", "proposed"))
    return client if request.param == "signed in" else anon


def static_links(page: str) -> list[str]:
    return LINK.findall(page)


# --- Links ---


@pytest.mark.parametrize("path", PAGES)
def test_every_page_links_static_files_only_by_content_hash(browser, path):
    page = browser.get(path).text

    links = static_links(page)
    assert links, "the page links its stylesheet and scripts"
    for link in links:
        found = VERSIONED.fullmatch(link)
        assert found is not None, link
        name, version = found.groups()
        assert version == file_hash(STATIC / name), link


def test_the_home_page_links_every_script_and_the_stylesheet(client):
    links = static_links(client.get("/").text)

    names = {found.group(1) for link in links if (found := VERSIONED.fullmatch(link))}
    assert names == {"app.css", "theme.js", "htmx.min.js", "home.js", "enter_sends.js"}


def test_no_template_has_a_plain_static_link():
    for template in TEMPLATES.rglob("*.html"):
        assert "/static/" not in template.read_text(encoding="utf-8"), template.name


# --- Hashes ---


def test_the_hash_is_the_start_of_the_sha256(tmp_path):
    path = tmp_path / "a.css"
    path.write_bytes(b"body { color: red; }")

    assert file_hash(path) == hashlib.sha256(b"body { color: red; }").hexdigest()[:10]


def test_changing_a_file_changes_its_hash(tmp_path):
    path = tmp_path / "a.css"
    path.write_bytes(b"body { color: red; }")
    before = file_hash(path)

    path.write_bytes(b"body { color: blue; }")

    assert file_hash(path) != before


def test_the_same_content_has_the_same_hash(tmp_path):
    (tmp_path / "a.css").write_bytes(b"same")
    (tmp_path / "b.css").write_bytes(b"same")

    assert file_hash(tmp_path / "a.css") == file_hash(tmp_path / "b.css")


def test_versions_cover_nested_files_by_their_served_path(tmp_path):
    (tmp_path / "fonts").mkdir()
    (tmp_path / "fonts" / "x.woff2").write_bytes(b"font")
    (tmp_path / "app.css").write_bytes(b"css")

    versions = StaticVersions(tmp_path)

    assert set(versions.hashes) == {"app.css", "fonts/x.woff2"}
    font_hash = file_hash(tmp_path / "fonts" / "x.woff2")
    assert versions.url("fonts/x.woff2") == f"/static/fonts/x.woff2?v={font_hash}"


def test_a_link_to_a_missing_file_fails(tmp_path):
    with pytest.raises(ValueError, match="no static file"):
        StaticVersions(tmp_path).url("gone.css")


# --- Cache headers for /static ---


def current_url(name: str) -> str:
    return f"/static/{name}?v={file_hash(STATIC / name)}"


@pytest.mark.parametrize("name", ["app.css", "theme.js", "home.js", "htmx.min.js"])
def test_the_current_version_may_be_kept_for_a_year(anon, name):
    response = anon.get(current_url(name))

    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_without_a_version_the_browser_must_revalidate(anon):
    response = anon.get("/static/app.css")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["etag"]


def test_an_old_version_must_be_revalidated(anon):
    response = anon.get("/static/app.css?v=0123456789")

    assert response.headers["cache-control"] == "no-cache"


def test_a_font_linked_from_the_stylesheet_must_be_revalidated(anon):
    response = anon.get("/static/fonts/Inter-Regular.woff2")

    assert response.status_code == 200
    assert response.headers["content-type"] == "font/woff2"
    assert response.headers["cache-control"] == "no-cache"


def test_revalidating_an_unchanged_file_is_a_304(anon):
    etag = anon.get("/static/app.css").headers["etag"]

    response = anon.get("/static/app.css", headers={"If-None-Match": etag})

    assert response.status_code == 304
    assert response.headers["cache-control"] == "no-cache"


def test_static_files_keep_the_security_headers(anon):
    headers = anon.get(current_url("app.css")).headers

    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["cache-control"] == IMMUTABLE


# --- Pages ---


@pytest.mark.parametrize("path", PAGES)
def test_pages_are_never_stored(browser, path):
    assert browser.get(path).headers["cache-control"] == "no-store"


def test_fragments_are_never_stored(client):
    assert client.get("/jobs/list").headers["cache-control"] == "no-store"
    assert client.get("/today").headers["cache-control"] == "no-store"


def test_sign_out_still_says_no_store(client):
    response = client.post("/sign-out", headers={"Origin": ORIGIN}, follow_redirects=False)

    assert response.headers["cache-control"] == "no-store"
