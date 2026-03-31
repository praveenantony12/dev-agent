"""
graph/nodes/test_nodes.py — Error-contract tests for all nodes.

These test that nodes:
  - Never raise (always return state with error field set)
  - Set error correctly on bad input
  - Preserve unrelated state fields

RUN:
  pytest graph/nodes/test_nodes.py -v
"""

from unittest.mock import patch

import pytest

from graph.state import DevAgentState


# ── Helpers ────────────────────────────────────────────────────────────────────

def base_state(**kwargs) -> DevAgentState:
    return DevAgentState(
        story="Add a feature",
        tasks=["task 1"],
        branch_name="",
        file_changes={},
        review_feedback="",
        review_approved=False,
        cicd_passed=False,
        cicd_output="",
        pr_url="",
        pr_number=0,
        loop_count=0,
        error=None,
        **kwargs,
    )


# ── planner_node ───────────────────────────────────────────────────────────────

@pytest.mark.unit
class TestPlannerNode:

    def test_empty_story_sets_error(self):
        from graph.nodes.planner_node import planner_node
        result = planner_node(base_state(story=""))
        assert result["error"] is not None
        assert result["tasks"] == []

    def test_chain_exception_sets_error(self):
        from graph.nodes.planner_node import planner_node
        with patch("graph.nodes.planner_node.run_planner",
                   side_effect=Exception("network error")):
            result = planner_node(base_state())
        assert result["error"] is not None
        assert isinstance(result, dict)

    def test_resets_loop_count_to_zero(self):
        from graph.nodes.planner_node import planner_node
        with patch("graph.nodes.planner_node.run_planner", return_value=["t1"]):
            result = planner_node(base_state(loop_count=5))
        assert result["loop_count"] == 0


# ── developer_node ─────────────────────────────────────────────────────────────

@pytest.mark.unit
class TestDeveloperNode:

    def test_empty_tasks_sets_error(self):
        from graph.nodes.developer_node import developer_node
        result = developer_node(base_state(tasks=[]))
        assert result["error"] is not None

    def test_increments_loop_count(self):
        from graph.nodes.developer_node import developer_node
        with patch("graph.nodes.developer_node.run_developer",
                   return_value={"agent.py": "content"}):
            with patch("graph.nodes.developer_node._apply_changes"):
                result = developer_node(base_state(loop_count=1))
        assert result["loop_count"] == 2

    def test_chain_exception_sets_error(self):
        from graph.nodes.developer_node import developer_node
        with patch("graph.nodes.developer_node.run_developer",
                   side_effect=Exception("LLM error")):
            result = developer_node(base_state())
        assert result["error"] is not None
        assert isinstance(result, dict)

    def test_clears_review_feedback_on_retry(self):
        from graph.nodes.developer_node import developer_node
        with patch("graph.nodes.developer_node.run_developer",
                   return_value={"agent.py": "content"}):
            with patch("graph.nodes.developer_node._apply_changes"):
                result = developer_node(
                    base_state(review_feedback="fix this")
                )
        assert result["review_feedback"] == ""


# ── reviewer_node ──────────────────────────────────────────────────────────────

@pytest.mark.unit
class TestReviewerNode:

    def test_chain_exception_sets_error(self):
        from graph.nodes.reviewer_node import reviewer_node
        with patch("graph.nodes.reviewer_node.run_reviewer",
                   side_effect=Exception("boom")):
            result = reviewer_node(base_state())
        assert result["error"] is not None
        assert isinstance(result, dict)

    def test_stores_approved_true(self):
        from graph.nodes.reviewer_node import reviewer_node
        with patch("graph.nodes.reviewer_node.run_reviewer",
                   return_value=(True, "")):
            result = reviewer_node(base_state())
        assert result["review_approved"] is True
        assert result["review_feedback"] == ""

    def test_stores_approved_false_with_feedback(self):
        from graph.nodes.reviewer_node import reviewer_node
        with patch("graph.nodes.reviewer_node.run_reviewer",
                   return_value=(False, "line 42 is wrong")):
            result = reviewer_node(base_state())
        assert result["review_approved"] is False
        assert "line 42" in result["review_feedback"]


# ── cicd_node ──────────────────────────────────────────────────────────────────

@pytest.mark.unit
class TestCicdNode:

    def test_empty_changes_passes_trivially(self):
        from graph.nodes.cicd_node import cicd_node
        result = cicd_node(base_state(file_changes={}))
        assert result["cicd_passed"] is True

    def test_syntax_error_fails(self):
        from graph.nodes.cicd_node import cicd_node
        result = cicd_node(base_state(
            file_changes={"agent.py": "def broken(:\n    pass"}
        ))
        assert result["cicd_passed"] is False
        assert "SYNTAX ERROR" in result["cicd_output"]

    def test_valid_python_passes_syntax(self):
        from graph.nodes.cicd_node import cicd_node
        result = cicd_node(base_state(
            file_changes={"app.py": "def main():\n    pass\n"}
        ))
        assert "SYNTAX OK" in result["cicd_output"]

    def test_missing_required_symbol_fails(self):
        from graph.nodes.cicd_node import cicd_node
        result = cicd_node(base_state(
            file_changes={"agent.py": "# empty file\n"}
        ))
        assert result["cicd_passed"] is False
        assert "REGRESSION" in result["cicd_output"]


# ── pr_node ────────────────────────────────────────────────────────────────────

@pytest.mark.unit
class TestPrNode:

    def test_empty_branch_name_sets_error(self):
        from graph.nodes.pr_node import pr_node
        result = pr_node(base_state(branch_name=""))
        assert result["error"] is not None

    def test_chain_exception_sets_error(self):
        from graph.nodes.pr_node import pr_node
        with patch("graph.nodes.pr_node.run_pr",
                   side_effect=Exception("network down")):
            result = pr_node(base_state(branch_name="dev-agent/feature-v1"))
        assert result["error"] is not None
        assert isinstance(result, dict)

    def test_stores_pr_url_and_number(self):
        from graph.nodes.pr_node import pr_node
        with patch("graph.nodes.pr_node.run_pr",
                   return_value=("https://github.com/org/repo/pull/42", 42, None)):
            result = pr_node(base_state(branch_name="dev-agent/feature-v1"))
        assert result["pr_url"] == "https://github.com/org/repo/pull/42"
        assert result["pr_number"] == 42
