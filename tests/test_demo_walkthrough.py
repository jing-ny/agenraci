"""The approval-gap walkthrough (docs/demo/approval-gap/) must match the code.

Every output block on that page is marked with the fixture it runs and the exit
code it expects. These tests run each command and compare the output line for
line, so the page cannot drift from the shipped behaviour (#82).
"""

import json
import re
import shlex
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agenraci.cli import app
from agenraci.linter import lint
from agenraci.loader import load_charter

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "docs" / "demo" / "approval-gap"
PAGE = (DEMO / "README.md").read_text(encoding="utf-8")

_BLOCK = re.compile(
    r"<!-- verify: (?P<file>\S+) exit=(?P<exit>\d)(?P<allow> allow-incomplete)? -->\n"
    r"```text\n(?P<body>.*?)```",
    re.S,
)
BLOCKS = list(_BLOCK.finditer(PAGE))

runner = CliRunner()


def test_demo_charter_is_valid():
    assert lint(load_charter(DEMO / "charter.yaml")) == []


def test_every_fixture_has_an_output_block():
    shown = {m["file"] for m in BLOCKS}
    assert shown == {p.name for p in DEMO.glob("*.json")}


@pytest.mark.parametrize(
    "block", BLOCKS,
    ids=[f"{m['file']}{'-allow' if m['allow'] else ''}" for m in BLOCKS])
def test_output_block_matches_cli(block, monkeypatch):
    monkeypatch.chdir(ROOT)  # the page shows paths relative to the repo root
    command, *expected = block["body"].splitlines()
    assert command.startswith("$ agenraci verify ")
    args = shlex.split(command[len("$ agenraci "):])
    assert args[args.index("--settings") + 1] == f"docs/demo/approval-gap/{block['file']}"
    assert ("--allow-incomplete" in args) == bool(block["allow"])

    result = runner.invoke(app, args)

    assert result.exit_code == int(block["exit"]), result.output
    assert result.output.splitlines() == expected


def test_allow_incomplete_does_not_hide_the_gap(monkeypatch):
    monkeypatch.chdir(ROOT)
    result = runner.invoke(app, [
        "verify", "docs/demo/approval-gap/charter.yaml",
        "--settings", "docs/demo/approval-gap/02-override-gap.json",
        "--allow-incomplete"])
    assert result.exit_code == 1


def test_page_quotes_the_charter_and_codeowners_exactly():
    charter_lines = set((DEMO / "charter.yaml").read_text(encoding="utf-8").splitlines())
    snippet = re.search(r"```yaml\n(.*?)```", PAGE, re.S).group(1)
    for line in snippet.splitlines():
        assert line in charter_lines, f"not in charter.yaml: {line!r}"
    for name in ("01-intended.json", "02-override-gap.json", "03-corrected.json"):
        codeowners = json.loads((DEMO / name).read_text(encoding="utf-8"))["codeowners"]
        assert f"```text\n{codeowners}```" in PAGE, f"CODEOWNERS of {name} not shown"


def test_readme_excerpt_is_taken_from_the_walkthrough():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    m = re.search(r"<!-- excerpt: (?P<file>\S+) -->\n```text\n(?P<body>.*?)```", readme, re.S)
    assert m, "README lost its approval-gap excerpt"
    full = next(b for b in BLOCKS if b["file"] == m["file"] and not b["allow"])
    full_lines = full["body"].splitlines()
    for line in m["body"].splitlines():
        assert line in full_lines, f"README excerpt line not in the walkthrough: {line!r}"
