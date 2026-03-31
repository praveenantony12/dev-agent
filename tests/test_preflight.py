"""
tests/test_preflight.py — Tests for preflight.py.

RUN:
  pytest tests/test_preflight.py -v
"""

import ast
from pathlib import Path
from unittest.mock import patch

import pytest

from preflight import CheckResult, check_dev_agent_syntax, check_target_repo_syntax


@pytest.mark.unit
class TestCheckResult:

    def test_ok_adds_to_passed(self, capsys):
        r = CheckResult()
        r.ok("all good")
        assert len(r.passed) == 1
        assert r.all_passed

    def test_fail_adds_to_failed(self, capsys):
        r = CheckResult()
        r.fail("something broke")
        assert len(r.failed) == 1
        assert not r.all_passed

    def test_warn_does_not_fail(self, capsys):
        r = CheckResult()
        r.warn("optional thing missing")
        assert r.all_passed
        assert len(r.warnings) == 1


@pytest.mark.unit
class TestDevAgentSyntax:

    def test_passes_on_clean_project(self, capsys):
        """The dev-agent project itself must have no syntax errors."""
        r = CheckResult()
        check_dev_agent_syntax(r)
        assert r.all_passed, f"Syntax errors found: {r.failed}"

    def test_detects_broken_file(self, tmp_path, capsys):
        """Verify that a broken .py file is caught by ast.parse."""
        broken = tmp_path / "broken.py"
        broken.write_text("def foo(:\n    pass\n")
        errors = []
        try:
            ast.parse(broken.read_text())
        except SyntaxError as e:
            errors.append(f"broken.py: line {e.lineno}: {e.msg}")
        assert len(errors) == 1
        assert "broken.py" in errors[0]


@pytest.mark.unit
class TestTargetRepoSyntax:
    """
    REPO_PATH and ALLOWED_FILES are imported at module level in preflight.py,
    so patch("preflight.REPO_PATH") and patch("preflight.ALLOWED_FILES") work.
    """

    def test_missing_repo_path_warns(self, capsys):
        """When REPO_PATH is empty, emit a warning not a failure."""
        r = CheckResult()
        with patch("preflight.REPO_PATH", ""):
            check_target_repo_syntax(r)
        assert r.all_passed
        assert len(r.warnings) == 1

    def test_valid_python_file_passes(self, tmp_path, capsys):
        """A syntactically valid target file passes the check."""
        target = tmp_path / "agent.py"
        target.write_text("class MyAgent:\n    pass\n")

        r = CheckResult()
        with patch("preflight.REPO_PATH", str(tmp_path)), patch(
            "preflight.ALLOWED_FILES", ["agent.py"]
        ):
            check_target_repo_syntax(r)

        assert r.all_passed, r.failed

    def test_broken_target_file_fails(self, tmp_path, capsys):
        """A syntactically broken target file triggers a failure."""
        target = tmp_path / "agent.py"
        target.write_text("class Broken(:\n    pass\n")

        r = CheckResult()
        with patch("preflight.REPO_PATH", str(tmp_path)), patch(
            "preflight.ALLOWED_FILES", ["agent.py"]
        ):
            check_target_repo_syntax(r)

        assert not r.all_passed
        assert any("agent.py" in f for f in r.failed)

    def test_missing_target_file_fails(self, tmp_path, capsys):
        """When an ALLOWED_FILE doesn't exist in the repo, fail clearly."""
        r = CheckResult()
        with patch("preflight.REPO_PATH", str(tmp_path)), patch(
            "preflight.ALLOWED_FILES", ["agent.py"]
        ):
            check_target_repo_syntax(r)

        assert not r.all_passed
        assert any("not found" in f for f in r.failed)
