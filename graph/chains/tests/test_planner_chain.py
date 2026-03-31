"""
graph/chains/tests/test_planner_chain.py — Tests for planner_chain.py.

RUN:
  pytest graph/chains/tests/test_planner_chain.py -v
  pytest graph/chains/tests/ -v -m unit
"""

import json
from unittest.mock import patch

import pytest


@pytest.mark.unit
class TestRunPlanner:

    def test_returns_list(self, mock_llm):
        mock_llm.return_value = json.dumps({"tasks": ["task 1", "task 2"]})
        from graph.chains.planner_chain import run_planner
        result = run_planner("Add dark mode")
        assert isinstance(result, list)

    def test_returns_correct_tasks(self, mock_llm):
        mock_llm.return_value = json.dumps({"tasks": ["Find the CSS", "Update colours"]})
        from graph.chains.planner_chain import run_planner
        result = run_planner("Add dark mode")
        assert result == ["Find the CSS", "Update colours"]

    def test_handles_json_parse_failure(self, mock_llm):
        mock_llm.return_value = "not valid json at all"
        from graph.chains.planner_chain import run_planner
        result = run_planner("Add dark mode")
        # Should return a list with the error message, not raise
        assert isinstance(result, list)
        assert len(result) > 0

    def test_handles_empty_tasks_array(self, mock_llm):
        mock_llm.return_value = json.dumps({"tasks": []})
        from graph.chains.planner_chain import run_planner
        result = run_planner("Add dark mode")
        assert result == []

    def test_strips_markdown_fences(self, mock_llm):
        raw = "```json\n" + json.dumps({"tasks": ["task A"]}) + "\n```"
        mock_llm.return_value = raw
        from graph.chains.planner_chain import run_planner
        result = run_planner("story")
        assert result == ["task A"]


@pytest.mark.unit
class TestParseTasks:

    def test_filters_non_string_tasks(self, mock_llm):
        mock_llm.return_value = json.dumps({"tasks": ["good task", 42, None]})
        from graph.chains.planner_chain import run_planner
        result = run_planner("story")
        # All converted to strings
        assert all(isinstance(t, str) for t in result)
