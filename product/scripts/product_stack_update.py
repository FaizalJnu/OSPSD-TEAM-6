"""Render a Portainer update from the checked-out stack and existing host variables."""

import json
import re
import sys
from pathlib import Path
from typing import Any


def stack_update(stack: dict[str, Any], stack_file: str, revision: str) -> dict[str, Any]:
    variables = stack.get("Env")
    if not isinstance(variables, list) or any(
        not isinstance(item, dict) or not isinstance(item.get("name"), str) for item in variables
    ):
        raise ValueError("Portainer did not return the stack's environment variables")
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or not stack_file.strip():
        raise ValueError("A full revision and a nonempty stack file are required")
    return {
        "stackFileContent": stack_file,
        "env": [item for item in variables if item["name"] not in {"IMAGE_TAG", "RELEASE"}]
        + [
            {"name": "IMAGE_TAG", "value": f"sha-{revision}"},
            {"name": "RELEASE", "value": revision},
        ],
        "prune": False,
        "pullImage": False,
    }


if __name__ == "__main__":
    source = (Path(__file__).resolve().parents[2] / "deploy" / "product-stack.yml").read_text()
    json.dump(stack_update(json.load(sys.stdin), source, sys.argv[1]), sys.stdout)
