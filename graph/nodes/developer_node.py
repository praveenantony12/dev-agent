"""
graph/nodes/developer_node.py — Orchestrates code implementation.

Reads:  state["tasks"], state["review_feedback"], state["cicd_output"],
        state["loop_count"], state["story"]
Writes: state["branch_name"], state["file_changes"], state["loop_count"]
"""

import ast as _ast
from pathlib import Path

from graph.chains.developer_chain import run_developer
from graph.consts import BASE_BRANCH, REPO_PATH, VERBOSE
from graph.state import DevAgentState


def developer_node(state: DevAgentState) -> DevAgentState:
    loop_count = state.get("loop_count", 0)

    if VERBOSE:
        print(f"\n👨‍💻 [developer_node] Iteration {loop_count + 1}")

    tasks = state.get("tasks", [])
    review_feedback = state.get("review_feedback", "")
    cicd_output = state.get("cicd_output", "")
    story = state.get("story", "update")

    if not tasks:
        return {**state, "file_changes": {}, "error": "developer_node: no tasks"}

    try:
        file_changes = run_developer(
            tasks=tasks,
            review_feedback=review_feedback,
            cicd_output=cicd_output,
            loop_count=loop_count,
        )

        # ── Validate syntax before accepting ──────────────────────────────
        valid_changes: dict[str, str] = {}
        for fname, content in file_changes.items():
            if _is_valid_python(fname, content):
                valid_changes[fname] = content
            else:
                if VERBOSE:
                    print(f"   ❌ {fname} failed syntax check — discarding")

        if not valid_changes and file_changes:
            # LLM produced output but it was all broken — preserve branch_name
            # so PR can still be attempted after max retries
            branch_name = (
                state.get("branch_name") or f"dev-agent/feature-v{loop_count + 1}"
            )
            return {
                **state,
                "branch_name": branch_name,
                "file_changes": {},
                "loop_count": loop_count + 1,
                "review_feedback": "The generated code had syntax errors. Fix and retry.",
                "error": None,
            }

        if VERBOSE:
            for fname in valid_changes:
                print(f"   ✏️  Modified: {fname}")

        branch_name = f"dev-agent/feature-v{loop_count + 1}"
        _apply_changes(branch_name, valid_changes, story)  # story passed explicitly

        return {
            **state,
            "branch_name": branch_name,
            "file_changes": valid_changes,
            "loop_count": loop_count + 1,
            "review_feedback": "",
            "review_approved": False,
            "cicd_passed": False,
            "error": None,
        }

    except Exception as exc:
        error = f"developer_node failed: {exc}"
        if VERBOSE:
            print(f"   ❌ {error}")
        return {**state, "file_changes": {}, "error": error}


# ── Helpers ────────────────────────────────────────────────────────────────────


def _is_valid_python(filename: str, content: str) -> bool:
    if not filename.endswith(".py"):
        return True
    if not content or len(content) < 50:
        return False
    try:
        _ast.parse(content)
        return True
    except SyntaxError as e:
        if VERBOSE:
            print(
                f"   ❌ Syntax error in generated {filename}: line {e.lineno}: {e.msg}"
            )
        return False


def _apply_changes(
    branch_name: str,
    file_changes: dict[str, str],
    story: str,  # ← explicit parameter, never references outer scope
) -> None:
    """Create git branch, write files, and commit immediately."""
    if not REPO_PATH:
        if VERBOSE:
            print("   ⚠️  REPO_PATH not set — skipping git operations")
        return

    if not file_changes:
        return

    try:
        import git

        repo = git.Repo(REPO_PATH)

        # Stash uncommitted changes so checkout never fails
        if repo.is_dirty(untracked_files=False):
            repo.git.stash("push", "-m", f"dev-agent stash before {branch_name}")
            if VERBOSE:
                print(f"   📦 Stashed uncommitted changes")

        # Get onto base branch
        repo.git.checkout(BASE_BRANCH)
        try:
            repo.git.pull("origin", BASE_BRANCH)
        except Exception:
            pass  # offline — continue

        # Create or switch to feature branch
        existing = [b.name for b in repo.branches]
        if branch_name in existing:
            repo.git.checkout(branch_name)
        else:
            repo.git.checkout("-b", branch_name)

        if VERBOSE:
            print(f"   🌿 Branch: {branch_name}")

        # Write files and stage them
        for filename, content in file_changes.items():
            path = Path(REPO_PATH) / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            repo.index.add([filename])
            if VERBOSE:
                print(f"   💾 Wrote {filename}")

        # Commit — without this the branch has no commits ahead of main
        # and GitHub rejects the PR with 422 "no commits between branches"
        commit_msg = f"feat: {story[:72]}"  # story is the explicit parameter
        repo.index.commit(commit_msg)
        if VERBOSE:
            print(f"   📦 Committed: {commit_msg[:60]}")

    except ImportError:
        if VERBOSE:
            print("   ⚠️  gitpython not installed — writing files without git")
        _write_files_only(file_changes)
    except Exception as exc:
        if VERBOSE:
            print(f"   ⚠️  Git error: {exc} — writing files without branch")
        _write_files_only(file_changes)


def _write_files_only(file_changes: dict[str, str]) -> None:
    for filename, file_content in file_changes.items():  # renamed to avoid shadow
        path = Path(REPO_PATH) / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(file_content, encoding="utf-8")
