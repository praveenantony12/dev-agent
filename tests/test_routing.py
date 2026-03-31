"""
tests/test_routing.py — Tests for graph/edges/routing.py.

Routing functions are pure — they read state and return a string.
Every branch must be tested explicitly.

RUN:
  pytest tests/test_routing.py -v
"""

import pytest

from graph.consts import DEVELOPER_NODE, MAX_LOOP_ITERATIONS, PR_NODE
from graph.edges.routing import route_after_cicd, route_after_reviewer
from graph.state import DevAgentState


def s(**kwargs) -> DevAgentState:
    return DevAgentState(
        story="test", tasks=[], branch_name="", file_changes={},
        review_feedback="", review_approved=False, cicd_passed=False,
        cicd_output="", pr_url="", pr_number=0,
        loop_count=kwargs.pop("loop_count", 1), error=None, **kwargs
    )


@pytest.mark.unit
class TestRouteAfterReviewer:

    def test_approved_routes_to_cicd(self):
        assert route_after_reviewer(s(review_approved=True)) == "cicd_node"

    def test_rejected_within_limit_routes_to_developer(self):
        result = route_after_reviewer(s(review_approved=False, loop_count=1))
        assert result == DEVELOPER_NODE

    def test_rejected_at_max_routes_to_cicd(self):
        result = route_after_reviewer(
            s(review_approved=False, loop_count=MAX_LOOP_ITERATIONS)
        )
        assert result == "cicd_node"

    def test_rejected_over_max_routes_to_cicd(self):
        result = route_after_reviewer(
            s(review_approved=False, loop_count=MAX_LOOP_ITERATIONS + 1)
        )
        assert result == "cicd_node"


@pytest.mark.unit
class TestRouteAfterCicd:

    def test_passed_routes_to_pr(self):
        assert route_after_cicd(s(cicd_passed=True)) == PR_NODE

    def test_failed_within_limit_routes_to_developer(self):
        result = route_after_cicd(s(cicd_passed=False, loop_count=1))
        assert result == DEVELOPER_NODE

    def test_failed_at_max_routes_to_pr(self):
        result = route_after_cicd(
            s(cicd_passed=False, loop_count=MAX_LOOP_ITERATIONS)
        )
        assert result == PR_NODE

    def test_failed_over_max_routes_to_pr(self):
        result = route_after_cicd(
            s(cicd_passed=False, loop_count=MAX_LOOP_ITERATIONS + 1)
        )
        assert result == PR_NODE
