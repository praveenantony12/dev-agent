"""
graph/state.py — Shared state for the dev-agent pipeline.

Every field has exactly one node that writes it.
Every field has a clear name that describes what it is, not how it's used.

OWNERSHIP MAP:
  story              → set by caller (runner.py) — never mutated
  tasks              → planner_node
  branch_name        → developer_node
  file_changes       → developer_node
  review_feedback    → reviewer_node
  review_approved    → reviewer_node
  cicd_passed        → cicd_node
  cicd_output        → cicd_node
  pr_url             → pr_node
  pr_number          → pr_node
  loop_count         → incremented by developer_node on each retry
  error              → any node that catches an exception
"""

from typing import Dict, List, Optional, TypedDict


class DevAgentState(TypedDict, total=False):

    # ── Input ──────────────────────────────────────────────────────────────────
    # The feature story / JIRA-style description fed into the system.
    # Set once before graph.invoke() — never overwritten by nodes.
    story: str

    # ── Planner output ─────────────────────────────────────────────────────────
    # Ordered list of specific code-change tasks derived from the story.
    tasks: List[str]

    # ── Developer output ───────────────────────────────────────────────────────
    # Name of the git branch created for this feature.
    branch_name: str

    # Map of filename → complete new file content.
    # Only files that changed are included.
    file_changes: Dict[str, str]

    # ── Reviewer output ────────────────────────────────────────────────────────
    # Free-text feedback. Empty string means approved.
    review_feedback: str

    # True when reviewer has no more feedback.
    review_approved: bool

    # ── CI/CD output ───────────────────────────────────────────────────────────
    cicd_passed: bool

    # Full stdout + stderr from the CI checks.
    cicd_output: str

    # ── PR output ──────────────────────────────────────────────────────────────
    pr_url: str
    pr_number: int

    # ── Loop control ───────────────────────────────────────────────────────────
    # How many times developer_node has run. Caps at MAX_LOOP_ITERATIONS.
    loop_count: int

    # ── Error propagation ──────────────────────────────────────────────────────
    # Set by any node that catches an exception.
    error: Optional[str]
