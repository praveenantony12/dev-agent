"""
tests/test_server.py — HTTP endpoint tests for api/server.py.

RUN:
  pytest tests/test_server.py -v
"""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from api.server import app

client = TestClient(app)


@pytest.mark.unit
class TestHealthEndpoints:

    def test_root_returns_200(self):
        assert client.get("/").status_code == 200

    def test_health_returns_healthy(self):
        assert client.get("/health").json()["status"] == "healthy"


@pytest.mark.unit
class TestRunEndpoint:

    def _mock_result(self, **kwargs):
        from graph.state import DevAgentState
        defaults = dict(
            story="test", tasks=["t1"], branch_name="dev-agent/feature-v1",
            file_changes={}, review_feedback="", review_approved=True,
            cicd_passed=True, cicd_output="", pr_url="https://gh.com/pull/1",
            pr_number=1, loop_count=1, error=None,
        )
        return DevAgentState(**{**defaults, **kwargs})

    def test_run_returns_200(self):
        with patch("api.server.run_story", return_value=self._mock_result()):
            resp = client.post("/run", json={"story": "Add dark mode"})
        assert resp.status_code == 200

    def test_run_returns_pr_url(self):
        with patch("api.server.run_story", return_value=self._mock_result()):
            data = client.post("/run", json={"story": "Add dark mode"}).json()
        assert data["pr_url"] == "https://gh.com/pull/1"

    def test_run_missing_story_returns_422(self):
        resp = client.post("/run", json={})
        assert resp.status_code == 422

    def test_run_returns_error_field_on_failure(self):
        with patch("api.server.run_story",
                   return_value=self._mock_result(error="something broke")):
            data = client.post("/run", json={"story": "bad story"}).json()
        assert data["error"] == "something broke"
