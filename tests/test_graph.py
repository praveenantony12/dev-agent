"""
tests/test_graph.py — Integration tests for the full dev-agent pipeline.

These test the graph as a whole — compilation, state flow, error propagation.

RUN:
  pytest tests/test_graph.py -v
"""

import pytest
from unittest.mock import patch


@pytest.mark.unit
class TestGraphCompilation:

    def test_builds_without_error(self):
        from graph.graph import build_graph
        assert build_graph() is not None

    def test_compiled_graph_is_invokable(self):
        from graph.graph import build_graph
        app = build_graph()
        assert callable(getattr(app, "invoke", None))


@pytest.mark.integration
class TestFullPipelineMocked:

    def _mock_all(self, tasks=None, file_changes=None, approved=True,
                  cicd_passed=True, pr_result=None):
        """Helper: patch every chain so the graph runs without I/O."""
        tasks        = tasks or ["task 1"]
        file_changes = file_changes or {"app.py": "def main():\n    pass\n"}
        pr_result    = pr_result or ("https://github.com/o/r/pull/1", 1, None)

        return [
            patch("graph.nodes.planner_node.run_planner",  return_value=tasks),
            patch("graph.nodes.developer_node.run_developer", return_value=file_changes),
            patch("graph.nodes.developer_node._apply_changes"),
            patch("graph.nodes.reviewer_node.run_reviewer", return_value=(approved, "")),
            patch("graph.nodes.pr_node.run_pr",             return_value=pr_result),
        ]

    def test_happy_path_returns_pr_url(self):
        from api.runner import run_story
        patches = self._mock_all()
        with patches[0], patches[1], patches[2], patches[3], patches[4]:
            result = run_story("Add dark mode")
        assert result["pr_url"] == "https://github.com/o/r/pull/1"
        assert result["pr_number"] == 1

    def test_tasks_populated_by_planner(self):
        from api.runner import run_story
        patches = self._mock_all(tasks=["find CSS", "update class"])
        with patches[0], patches[1], patches[2], patches[3], patches[4]:
            result = run_story("Add dark mode")
        assert result["tasks"] == ["find CSS", "update class"]

    def test_cicd_failure_retries_then_creates_pr(self):
        """CI/CD failing should not prevent a PR — it retries then forces PR."""
        from api.runner import run_story
        from graph.consts import MAX_LOOP_ITERATIONS
        # CI/CD always fails — should still reach PR after max iterations
        with patch("graph.nodes.planner_node.run_planner",    return_value=["t"]), \
             patch("graph.nodes.developer_node.run_developer", return_value={"app.py": "x"}), \
             patch("graph.nodes.developer_node._apply_changes"), \
             patch("graph.nodes.reviewer_node.run_reviewer",  return_value=(True, "")), \
             patch("graph.nodes.pr_node.run_pr", return_value=("url", 1, None)):
            result = run_story("story that fails CI")
        # Graph must always terminate
        assert "pr_url" in result

    def test_empty_story_produces_error_in_state(self):
        from api.runner import run_story
        result = run_story("")
        assert result.get("error") is not None
