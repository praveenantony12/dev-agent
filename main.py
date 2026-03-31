"""
main.py — Entry point for dev-agent.

LOCAL (full pipeline):
  uv run python main.py --story "..."

LOCAL (phase-by-phase, for development and debugging):
  uv run python main.py --phase 1   # planner only
  uv run python main.py --phase 2   # planner + developer
  uv run python main.py --phase 3   # planner + developer + reviewer
  uv run python main.py --phase 4   # planner + developer + reviewer + cicd
  uv run python main.py --phase 5   # full pipeline including PR (default)

RENDER: PORT is set automatically → starts FastAPI server
"""

import argparse
import os
import sys

DEFAULT_STORY = (
    "Currently the story segments are asked to not go beyond 4 to 5 sentences. "
    "Modify that to be 8 to 9 sentences."
)


def run_phase_1(story: str) -> None:
    """Planner only — shows what tasks the agent would create."""
    print("\n📋 Running Phase 1: Planner\n")
    from graph.chains.planner_chain import run_planner

    tasks = run_planner(story)
    # Note: run_planner already prints the tasks when VERBOSE=true.
    # No second print here.


def run_phase_2(story: str) -> None:
    """Planner + Developer — shows what code changes would be written."""
    run_phase_1(story)

    print("\n\n👨‍💻 Running Phase 2: Developer\n")
    from graph.chains.developer_chain import run_developer
    from graph.chains.planner_chain import run_planner

    tasks = run_planner(story)
    file_changes = run_developer(tasks=tasks, loop_count=0)
    if file_changes:
        for fname, content in file_changes.items():
            print(f"\n📄 {fname} ({len(content)} chars):")
            # Show first 20 lines so it's readable
            lines = content.split("\n")[:20]
            print("\n".join(f"   {l}" for l in lines))
            if len(content.split("\n")) > 20:
                print("   ... (truncated)")
    else:
        print("⚠️  No file changes returned. Check REPO_PATH in .env")


def run_phase_3(story: str) -> None:
    """Planner + Developer + Reviewer."""
    from graph.chains.developer_chain import run_developer
    from graph.chains.planner_chain import run_planner
    from graph.chains.reviewer_chain import run_reviewer

    print("\n📋 Phase 1: Planner")
    tasks = run_planner(story)
    print(f"   {len(tasks)} tasks generated")

    print("\n👨‍💻 Phase 2: Developer")
    file_changes = run_developer(tasks=tasks, loop_count=0)
    print(f"   {len(file_changes)} file(s) changed")

    print("\n🔍 Phase 3: Reviewer")
    approved, feedback = run_reviewer(tasks, file_changes)
    if approved:
        print("   ✅ Reviewer approved")
    else:
        print(f"   ❌ Reviewer rejected: {feedback}")


def run_phase_4(story: str) -> None:
    """Planner + Developer + Reviewer + CI/CD."""
    from graph.chains.developer_chain import run_developer
    from graph.chains.planner_chain import run_planner
    from graph.chains.reviewer_chain import run_reviewer
    from graph.nodes.cicd_node import cicd_node
    from graph.state import DevAgentState

    print("\n📋 Phase 1: Planner")
    tasks = run_planner(story)
    print(f"   {len(tasks)} tasks")

    print("\n👨‍💻 Phase 2: Developer")
    file_changes = run_developer(tasks=tasks, loop_count=0)
    print(f"   {len(file_changes)} file(s) changed")

    print("\n🔍 Phase 3: Reviewer")
    approved, feedback = run_reviewer(tasks, file_changes)
    print(f"   {'✅ approved' if approved else f'❌ rejected: {feedback}'}")

    print("\n🔧 Phase 4: CI/CD")
    state = DevAgentState(
        story=story,
        tasks=tasks,
        file_changes=file_changes,
        branch_name="",
        review_feedback="",
        review_approved=approved,
        cicd_passed=False,
        cicd_output="",
        pr_url="",
        pr_number=0,
        loop_count=1,
        error=None,
    )
    result = cicd_node(state)
    if result["cicd_passed"]:
        print("   ✅ All CI/CD checks passed")
    else:
        print(f"   ❌ CI/CD failed:\n{result['cicd_output']}")


def run_full_pipeline(story: str) -> None:
    """Full pipeline via the graph (Phase 5)."""
    from api.runner import run_story

    result = run_story(story)

    print("\n" + "=" * 60)
    print("  RESULT")
    print("=" * 60)

    if result.get("error") and not result.get("pr_url"):
        print(f"\n❌ Error: {result['error']}")
    elif result.get("pr_url"):
        print(f"\n✅ PR created: {result['pr_url']}")
        print(f"   Tasks:      {len(result.get('tasks', []))}")
        print(f"   Iterations: {result.get('loop_count', 0)}")
        print(f"   CI/CD:      {'passed' if result.get('cicd_passed') else 'failed'}")
    else:
        print("\n⚠️  Completed without PR. Check logs above.")

    print("\n" + "=" * 60 + "\n")


def main() -> None:
    if os.environ.get("PORT"):
        from api.server import main as serve

        serve()
        return

    parser = argparse.ArgumentParser(description="dev-agent: autonomous coding agent")
    parser.add_argument(
        "--story",
        type=str,
        default=DEFAULT_STORY,
        help="The feature story to implement",
    )
    parser.add_argument(
        "--visualise",
        action="store_true",
        help="Render the graph as a PNG diagram and open it, then exit",
    )
    parser.add_argument(
        "--phase",
        type=int,
        default=5,
        choices=[1, 2, 3, 4, 5],
        help=(
            "How far to run: "
            "1=planner only, 2=+developer, 3=+reviewer, "
            "4=+cicd, 5=full pipeline with PR (default)"
        ),
    )
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print(f"  dev-agent  [phase {args.phase}/5]")
    print("=" * 60)
    print(f"\n📖 Story: {args.story}\n")

    if args.visualise:
        from visualise import show_graph

        show_graph()
        return

    # ── Pre-flight: validate everything before spending any tokens ─────────────
    from preflight import run_preflight

    if not run_preflight(story=args.story):
        sys.exit(1)

    phases = {
        1: run_phase_1,
        2: run_phase_2,
        3: run_phase_3,
        4: run_phase_4,
        5: run_full_pipeline,
    }
    phases[args.phase](args.story)


if __name__ == "__main__":
    main()
