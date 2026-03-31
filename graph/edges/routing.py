"""
graph/edges/routing.py — All routing functions for the dev-agent graph.

THE LOOP LOGIC:
  After reviewer:
    approved=False AND loop_count < MAX  → back to developer (retry)
    approved=False AND loop_count >= MAX → force forward to cicd anyway
    approved=True                        → proceed to cicd

  After cicd:
    passed=False AND loop_count < MAX    → back to developer (retry)
    passed=False AND loop_count >= MAX   → force forward to pr anyway
    passed=True                          → proceed to pr

  This means the system always terminates and always creates a PR —
  even if review/CI never fully passes. The human sees the state
  in the PR description and decides whether to merge.
"""

from langgraph.graph import END

from graph.consts import (
    DEVELOPER_NODE,
    MAX_LOOP_ITERATIONS,
    PR_NODE,
    VERBOSE,
)
from graph.state import DevAgentState


def route_after_reviewer(state: DevAgentState) -> str:
    loop_count     = state.get("loop_count", 0)
    review_approved = state.get("review_approved", False)

    if review_approved:
        if VERBOSE:
            print(f"   🔀 [router] Review approved → cicd")
        return "cicd_node"

    if loop_count >= MAX_LOOP_ITERATIONS:
        if VERBOSE:
            print(f"   🔀 [router] Max iterations reached → forcing cicd anyway")
        return "cicd_node"

    if VERBOSE:
        print(f"   🔀 [router] Review rejected (loop {loop_count}) → developer retry")
    return DEVELOPER_NODE


def route_after_cicd(state: DevAgentState) -> str:
    loop_count  = state.get("loop_count", 0)
    cicd_passed = state.get("cicd_passed", False)

    if cicd_passed:
        if VERBOSE:
            print(f"   🔀 [router] CI/CD passed → pr")
        return PR_NODE

    if loop_count >= MAX_LOOP_ITERATIONS:
        if VERBOSE:
            print(f"   🔀 [router] Max iterations reached → forcing pr anyway")
        return PR_NODE

    if VERBOSE:
        print(f"   🔀 [router] CI/CD failed (loop {loop_count}) → developer retry")
    return DEVELOPER_NODE
