"""Verifies the packaged `domain-tools` console script (pyproject entry point).

This is NEW behavior relative to the loose script: after `uv tool install .`
(or `pip install -e .`) a `domain-tools` command must exist on PATH and behave
identically to invoking the module. Red before packaging, green after.
"""

import shutil
import subprocess

import pytest

CONSOLE = shutil.which("domain-tools")


def test_console_script_is_on_path():
    assert CONSOLE is not None, (
        "domain-tools console script not found on PATH — package not installed. "
        "Run `uv tool install .` (or `pip install -e .`) to build the entry point."
    )


def test_console_script_help_lists_subcommands():
    if CONSOLE is None:
        pytest.fail("domain-tools not installed (see test_console_script_is_on_path)")
    result = subprocess.run(
        [CONSOLE, "--help"], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    for sub in ("discover", "enhance", "prune", "query", "export", "import"):
        assert sub in result.stdout, f"subcommand '{sub}' missing from --help"


def test_console_script_runs_query_end_to_end(seeded_project):
    if CONSOLE is None:
        pytest.fail("domain-tools not installed (see test_console_script_is_on_path)")
    result = subprocess.run(
        [CONSOLE, "query", "--project-root", str(seeded_project), "--all"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip(), "query --all produced no output on seeded project"
