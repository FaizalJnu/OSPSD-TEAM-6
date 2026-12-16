"""Isolate each Postgres test in a fresh schema."""

import os
import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import text

from meeting_prep.db import create_engine_for, database_url


@pytest.fixture
def postgres_url() -> Iterator[str]:
    base = os.environ.get("TEST_DATABASE_URL", "")
    if not base:
        pytest.fail("set TEST_DATABASE_URL to a Postgres database to run the postgres tests")
    schema = f"test_{uuid.uuid4().hex[:12]}"
    admin = create_engine_for(base)
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    # Every connection made from this URL works in the new schema.
    url = database_url(base).update_query_dict({"options": f"-csearch_path={schema}"})
    try:
        yield url.render_as_string(hide_password=False)
    finally:
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()
