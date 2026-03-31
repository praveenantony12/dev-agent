"""
tests/conftest.py — Shared pytest fixtures for dev-agent.
"""

from unittest.mock import patch

import pytest

from graph.state import DevAgentState


# ── State factories ────────────────────────────────────────────────────────────

@pytest.fixture
def base_state() -> DevAgentState:
    return DevAgentState(
        story="Add a dark mode toggle",
        tasks=["Find the CSS file", "Add toggle class"],
        branch_name="dev-agent/feature-v1",
        file_changes={"app.py": "def main():\n    pass\n"},
        review_feedback="",
        review_approved=False,
        cicd_passed=False,
        cicd_output="",
        pr_url="",
        pr_number=0,
        loop_count=1,
        error=None,
    )


@pytest.fixture
def approved_state(base_state) -> DevAgentState:
    return {**base_state, "review_approved": True, "cicd_passed": True}


@pytest.fixture
def error_state(base_state) -> DevAgentState:
    return {**base_state, "error": "Something broke."}


# ── LLM mock ──────────────────────────────────────────────────────────────────

@pytest.fixture
def mock_llm():
    """
    Patches call_llm for chain tests.
    Use mock_llm.return_value = "..." to set the response.
    """
    with patch("graph.chains.llm_chain.call_llm") as mock:
        mock.return_value = '{"tasks": ["task 1"]}'
        yield mock


@pytest.fixture
def mock_run_planner():
    with patch("graph.nodes.planner_node.run_planner") as mock:
        mock.return_value = ["task 1", "task 2"]
        yield mock


@pytest.fixture
def mock_run_developer():
    with patch("graph.nodes.developer_node.run_developer") as mock:
        mock.return_value = {"app.py": "def main():\n    pass\n"}
        yield mock


@pytest.fixture
def mock_apply_changes():
    with patch("graph.nodes.developer_node._apply_changes") as mock:
        yield mock


@pytest.fixture
def mock_run_reviewer():
    with patch("graph.nodes.reviewer_node.run_reviewer") as mock:
        mock.return_value = (True, "")
        yield mock


@pytest.fixture
def mock_run_pr():
    with patch("graph.nodes.pr_node.run_pr") as mock:
        mock.return_value = ("https://github.com/org/repo/pull/1", 1, None)
        yield mock
