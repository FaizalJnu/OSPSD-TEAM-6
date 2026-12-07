"""Versioned links to the files under static/, and how long browsers may keep them.

Every link a template makes to a static file carries the file's content hash,
/static/app.css?v=<hash>, so a file that changes in a deploy gets a new URL and
browsers fetch it. The hashes are computed once, when the app is built.

A request whose ?v= matches the file's current hash may be cached for a year:
that URL never names other content. Anything else (no ?v=, an old ?v= from a page
saved before a deploy, or a font linked from inside app.css) must be revalidated
on every use; the ETag makes that a cheap 304 when nothing changed.
"""

import hashlib
from pathlib import Path

HASH_LENGTH = 10
IMMUTABLE = "public, max-age=31536000, immutable"
REVALIDATE = "no-cache"


def file_hash(path: Path) -> str:
    """The first 10 hex characters of the file's sha256."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()[:HASH_LENGTH]


class StaticVersions:
    """The content hash of every file under one directory, keyed by its served path."""

    def __init__(self, directory: Path) -> None:
        self.hashes = {
            path.relative_to(directory).as_posix(): file_hash(path)
            for path in sorted(directory.rglob("*"))
            if path.is_file()
        }

    def url(self, name: str) -> str:
        """'/static/app.css?v=<hash>'. An unknown name fails, so a typo cannot ship."""
        if name not in self.hashes:
            raise ValueError(f"no static file named {name!r}")
        return f"/static/{name}?v={self.hashes[name]}"

    def cache_control(self, name: str, version: str | None) -> str:
        """A year for the current version of a file; revalidate for anything else."""
        if version is not None and self.hashes.get(name) == version:
            return IMMUTABLE
        return REVALIDATE
