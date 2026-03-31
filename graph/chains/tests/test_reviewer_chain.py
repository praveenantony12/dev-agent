"""
graph/chains/tests/test_reviewer_chain.py — Tests for reviewer_chain.py.

RUN:
  pytest graph/chains/tests/test_reviewer_chain.py -v
"""

import json
from unittest.mock import patch

import pytest


@pytest.mark.unit
class TestRunReviewer:

    def test_returns_approved_true_on_clean_review(self, mock_llm):
        mock_llm.return_value = json.dumps({"approved": True, "feedback": ""})
        from graph.chains.reviewer_chain import run_reviewer
        approved, feedback = run_reviewer(["task 1"], {"agent.py": "content"})
        assert approved is True
        assert feedback == ""

    def test_returns_approved_false_with_feedback(self, mock_llm):
        mock_llm.return_value = json.dumps({
            "approved": False,
            "feedback": "Line 42 still has the old value."
        })
        from graph.chains.reviewer_chain import run_reviewer
        approved, feedback = run_reviewer(["task 1"], {"agent.py": "content"})
        assert approved is False
        assert "Line 42" in feedback

    def test_empty_file_changes_returns_not_approved(self, mock_llm):
        from graph.chains.reviewer_chain import run_reviewer
        approved, feedback = run_reviewer(["task 1"], {})
        assert approved is False
        assert feedback != ""
        mock_llm.assert_not_called()

    def test_handles_json_parse_failure(self, mock_llm):
        mock_llm.return_value = "not json"
        from graph.chains.reviewer_chain import run_reviewer
        approved, feedback = run_reviewer(["task"], {"f.py": "c"})
        assert approved is False
        assert len(feedback) > 0

    def test_strips_whitespace_from_feedback(self, mock_llm):
        mock_llm.return_value = json.dumps({
            "approved": False,
            "feedback": "  spaces around  "
        })
        from graph.chains.reviewer_chain import run_reviewer
        _, feedback = run_reviewer(["task"], {"f.py": "c"})
        assert feedback == "spaces around"
