"""Deployment updates use repository routing while preserving the host's variables."""

import copy
import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "product_stack_update.py"
REVISION = "a" * 40


def test_cli_uses_checked_out_stack_instead_of_the_old_host_file():
    old = {
        "Env": [
            {"name": "DATABASE_URL", "value": "only-a-test-database"},
            {"name": "CUSTOM_SETTING", "value": "keep-me"},
            {"name": "IMAGE_TAG", "value": "old-image"},
            {"name": "RELEASE", "value": "old-release"},
        ],
        "StackFileContent": "stale host routing without the usage endpoint",
    }
    result = subprocess.run(
        [sys.executable, str(SCRIPT), REVISION],
        input=json.dumps(old),
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(result.stdout)
    source = SCRIPT.parents[2] / "deploy" / "product-stack.yml"
    assert payload["stackFileContent"] == source.read_text()
    assert payload["env"] == [
        *old["Env"][:2],
        {"name": "IMAGE_TAG", "value": f"sha-{REVISION}"},
        {"name": "RELEASE", "value": REVISION},
    ]
    assert payload["prune"] is False
    assert payload["pullImage"] is False
    assert result.stderr == ""


def test_rendering_does_not_mutate_the_stack_read_from_portainer():
    render = runpy.run_path(str(SCRIPT))["stack_update"]
    stack = {"Env": [{"name": "IMAGE_TAG", "value": "old"}]}
    before = copy.deepcopy(stack)
    render(stack, "services: {}", REVISION)
    assert stack == before


@pytest.mark.parametrize("variables", [None, {}, ["bad"], [{"value": "missing-name"}]])
def test_bad_stack_metadata_is_rejected_before_the_update(variables):
    render = runpy.run_path(str(SCRIPT))["stack_update"]
    with pytest.raises(ValueError, match="environment variables"):
        render({"Env": variables}, "services: {}", REVISION)
