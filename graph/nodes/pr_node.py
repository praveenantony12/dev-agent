"""
graph/nodes/pr_node.py — Creates the GitHub PR and notifies the human.

Reads:  state["branch_name"], state["story"], state["tasks"],
        state["cicd_output"], state["loop_count"]
Writes: state["pr_url"], state["pr_number"]
"""

from graph.chains.pr_chain import run_pr
from graph.consts import VERBOSE
from graph.state import DevAgentState


def pr_node(state: DevAgentState) -> DevAgentState:
    if VERBOSE:
        print(f"\n🚀 [pr_node] Creating GitHub PR...")

    branch_name = state.get("branch_name", "")
    story = state.get("story", "")
    tasks = state.get("tasks", [])
    cicd_output = state.get("cicd_output", "")
    loop_count = state.get("loop_count", 1)

    if not branch_name:
        # This happens when the developer never produced valid file changes
        # across all iterations. Check VERBOSE output above for the root cause.
        return {
            **state,
            "pr_url": "",
            "pr_number": 0,
            "error": (
                "pr_node: branch_name is empty. "
                "The developer node failed to produce valid code on all iterations. "
                "Check the developer/reviewer output above for the root cause."
            ),
        }

    try:
        pr_url, pr_number, error = run_pr(
            branch_name=branch_name,
            story=story,
            tasks=tasks,
            cicd_output=cicd_output,
            loop_count=loop_count,
        )

        if error:
            if VERBOSE:
                print(f"   ⚠️  PR step: {error}")
            return {
                **state,
                "pr_url": pr_url or "",
                "pr_number": pr_number,
                "error": error,
            }

        _print_completion(pr_url, pr_number)
        return {**state, "pr_url": pr_url, "pr_number": pr_number, "error": None}

    except Exception as exc:
        error = f"pr_node failed: {exc}"
        if VERBOSE:
            print(f"   ❌ {error}")
        return {**state, "pr_url": "", "pr_number": 0, "error": error}


def _print_completion(pr_url: str, pr_number: int) -> None:
    print("\n" + "=" * 60)
    print("✅  DEV-AGENT COMPLETE")
    print("=" * 60)
    print(f"\n🔗 PR #{pr_number}: {pr_url}")
    print("\n📋 Review and merge in GitHub.")
    print("   The agent's job is done.\n")
    print("=" * 60 + "\n")
