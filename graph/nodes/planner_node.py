"""
graph/nodes/planner_node.py — Orchestrates the planning step.

Reads:  state["story"]
Writes: state["tasks"], state["loop_count"] (reset to 0)
"""

from graph.chains.planner_chain import run_planner
from graph.consts import VERBOSE
from graph.state import DevAgentState


def planner_node(state: DevAgentState) -> DevAgentState:
    if VERBOSE:
        story_preview = (state.get("story") or "")[:80]
        print(f"\n🎯 [planner_node] Story: '{story_preview}'")

    story = (state.get("story") or "").strip()

    if not story:
        return {
            **state,
            "tasks": [],
            "loop_count": 0,
            "error": "planner_node: story is empty",
        }

    try:
        tasks = run_planner(story)
        # run_planner() already prints tasks when VERBOSE=true — no duplicate print here
        return {**state, "tasks": tasks, "loop_count": 0, "error": None}

    except Exception as exc:
        error = f"planner_node failed: {exc}"
        if VERBOSE:
            print(f"   ❌ {error}")
        return {**state, "tasks": [], "loop_count": 0, "error": error}
