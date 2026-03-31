"""
graph/nodes/reviewer_node.py — Orchestrates the code review step.

Reads:  state["tasks"], state["file_changes"]
Writes: state["review_feedback"], state["review_approved"]
"""

from graph.chains.reviewer_chain import run_reviewer
from graph.consts import VERBOSE
from graph.state import DevAgentState


def reviewer_node(state: DevAgentState) -> DevAgentState:
    if VERBOSE:
        print(f"\n🔍 [reviewer_node] Reviewing iteration {state.get('loop_count', 1)}")

    tasks = state.get("tasks", [])
    file_changes = state.get("file_changes", {})

    try:
        approved, feedback = run_reviewer(tasks, file_changes)

        return {
            **state,
            "review_approved": approved,
            "review_feedback": feedback,
            "error": None,
        }

    except Exception as exc:
        error = f"reviewer_node failed: {exc}"
        if VERBOSE:
            print(f"   ❌ {error}")
        return {
            **state,
            "review_approved": False,
            "review_feedback": "",
            "error": error,
        }
