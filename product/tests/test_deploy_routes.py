"""The public gateway must send each signed-in API route to the user API."""

import re
from pathlib import Path

from fastapi.routing import APIRoute

from tests.test_user_api import setup as setup

STACK = Path(__file__).resolve().parents[2] / "deploy" / "product-stack.yml"


def test_gateway_covers_the_signed_in_api_routes(setup):
    *_, app = setup
    rule = next(line for line in STACK.read_text().splitlines() if "-api.rule=" in line)
    matchers = re.findall(r"\b(Path|PathPrefix|PathRegexp)\(`([^`]+)`\)", rule)
    assert matchers, "The user API must have a public gateway rule"

    def matches(path: str) -> bool:
        for kind, pattern in matchers:
            if kind == "Path" and path == pattern:
                return True
            if kind == "PathPrefix" and path.startswith(pattern):
                return True
            if kind == "PathRegexp" and re.search(pattern.replace("$$", "$"), path):
                return True
        return False

    missing = []
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/v1/"):
            path = re.sub(r"\{[^}]+\}", "a" * 32, route.path)
            if not matches(path):
                missing.append(route.path)

    assert missing == [], f"User API routes would fall through to the web interface: {missing}"
