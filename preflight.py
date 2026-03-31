"""
preflight.py — Pre-flight checks that run BEFORE any LLM tokens are spent.

WHY THIS EXISTS:
  Every LLM call in the pipeline costs tokens. If dev-agent itself has a
  broken import, or the target repo file has a syntax error that would make
  the CI/CD node fail anyway, we want to know immediately — not after burning
  2,000 tokens on planning and development.

  This module runs synchronously before main() invokes the graph.

WHAT IT CHECKS:

  1. Environment — required env vars are set
  2. dev-agent syntax — every .py file in this project parses cleanly
  3. Target repo — ALLOWED_FILES in REPO_PATH exist and parse cleanly
  4. Imports — key modules can be imported without error
  5. Graph compilation — the LangGraph StateGraph wires correctly

  Any failure prints a clear message and exits before a single token is spent.

HOW TO RUN STANDALONE:
  uv run python preflight.py
"""

import ast
import importlib
import os
import sys
from pathlib import Path

# Import consts at module level so patch("preflight.X") works in tests
from graph.consts import (
    ALLOWED_FILES,
    GITHUB_OWNER,
    GITHUB_REPO,
    GITHUB_TOKEN,
    GROQ_API_KEY,
    REPO_PATH,
)


# ── ANSI colours (plain text fallback if not a tty) ───────────────────────────
def _green(s: str) -> str:
    return f"\033[32m{s}\033[0m" if sys.stdout.isatty() else s


def _red(s: str) -> str:
    return f"\033[31m{s}\033[0m" if sys.stdout.isatty() else s


def _yellow(s: str) -> str:
    return f"\033[33m{s}\033[0m" if sys.stdout.isatty() else s


def _bold(s: str) -> str:
    return f"\033[1m{s}\033[0m" if sys.stdout.isatty() else s


# ── Result collector ───────────────────────────────────────────────────────────


class CheckResult:
    def __init__(self):
        self.passed: list[str] = []
        self.failed: list[str] = []
        self.warnings: list[str] = []

    def ok(self, msg: str) -> None:
        self.passed.append(msg)
        print(f"  {_green('✅')} {msg}")

    def fail(self, msg: str) -> None:
        self.failed.append(msg)
        print(f"  {_red('❌')} {msg}")

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)
        print(f"  {_yellow('⚠️ ')} {msg}")

    @property
    def all_passed(self) -> bool:
        return len(self.failed) == 0


# ── Individual check groups ────────────────────────────────────────────────────


def check_environment(r: CheckResult) -> None:
    """Check required environment variables are set."""
    if GROQ_API_KEY:
        r.ok("GROQ_API_KEY is set")
    else:
        r.fail("GROQ_API_KEY is not set — add it to .env")

    if REPO_PATH:
        path = Path(REPO_PATH)
        if path.exists():
            r.ok(f"REPO_PATH exists: {REPO_PATH}")
        else:
            r.fail(f"REPO_PATH does not exist: {REPO_PATH}")
    else:
        r.fail("REPO_PATH is not set — add it to .env")

    if GITHUB_TOKEN:
        r.ok("GITHUB_TOKEN is set")
    else:
        r.warn("GITHUB_TOKEN is not set — PR creation will be skipped")

    if GITHUB_OWNER and GITHUB_REPO:
        r.ok(f"GitHub target: {GITHUB_OWNER}/{GITHUB_REPO}")
    else:
        r.warn("GITHUB_OWNER or GITHUB_REPO not set — PR creation will fail")


def check_dev_agent_syntax(r: CheckResult) -> None:
    """Syntax-check every .py file in the dev-agent project."""
    project_root = Path(__file__).parent
    py_files = [
        p
        for p in project_root.rglob("*.py")
        if "__pycache__" not in str(p) and ".venv" not in str(p)
    ]
    py_files.sort()

    errors = []
    for path in py_files:
        try:
            ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as e:
            errors.append(f"{path.relative_to(project_root)}: line {e.lineno}: {e.msg}")

    if errors:
        for err in errors:
            r.fail(f"Syntax error in dev-agent: {err}")
    else:
        r.ok(f"dev-agent syntax clean ({len(py_files)} files)")


def check_target_repo_syntax(r: CheckResult) -> None:
    """Syntax-check the ALLOWED_FILES in the target repo."""
    if not REPO_PATH:
        r.warn("Skipping target repo check — REPO_PATH not set")
        return

    repo = Path(REPO_PATH)
    found = 0

    for filename in ALLOWED_FILES:
        path = repo / filename
        if not path.exists():
            r.fail(f"Target file not found: {path}")
            continue

        found += 1
        content = path.read_text(encoding="utf-8")
        try:
            ast.parse(content)
            r.ok(
                f"Target file syntax clean: {filename} ({len(content.splitlines())} lines)"
            )
        except SyntaxError as e:
            r.fail(
                f"Syntax error in target {filename} BEFORE agent runs: "
                f"line {e.lineno}: {e.msg}\n"
                f"    Fix this first — the agent cannot improve broken source."
            )

    if found == 0:
        r.fail(f"None of ALLOWED_FILES found in {REPO_PATH}")


def check_imports(r: CheckResult) -> None:
    """Verify key dev-agent modules can be imported."""
    modules = [
        ("graph.state", "DevAgentState"),
        ("graph.consts", "MODEL_NAME"),
        ("graph.chains.llm_chain", "call_llm"),
        ("graph.chains.planner_chain", "run_planner"),
        ("graph.chains.developer_chain", "run_developer"),
        ("graph.chains.reviewer_chain", "run_reviewer"),
        ("graph.chains.pr_chain", "run_pr"),
    ]

    for module_name, symbol in modules:
        try:
            mod = importlib.import_module(module_name)
            if not hasattr(mod, symbol):
                r.fail(f"{module_name}.{symbol} — symbol missing after import")
            else:
                r.ok(f"Import OK: {module_name}.{symbol}")
        except ImportError as e:
            r.fail(f"Cannot import {module_name}: {e}")
        except Exception as e:
            r.fail(f"Error importing {module_name}: {e}")


def check_graph_compilation(r: CheckResult) -> None:
    """Verify the LangGraph StateGraph compiles without error."""
    try:
        from graph.graph import build_graph

        app = build_graph()
        assert app is not None
        r.ok("LangGraph StateGraph compiles cleanly")
    except Exception as e:
        r.fail(f"Graph failed to compile: {e}")


# ── Main entry point ───────────────────────────────────────────────────────────


def run_preflight(story: str = "") -> bool:
    """
    Run all pre-flight checks.

    Args:
        story: The story about to be run (shown in output for context).

    Returns:
        True if all checks passed, False if any failed.
    """
    print(_bold("\n🔍 Pre-flight checks"))
    print("─" * 50)

    if story:
        story_preview = story[:80] + "..." if len(story) > 80 else story
        print(f"  Story: {story_preview}\n")

    r = CheckResult()

    groups = [
        ("Environment", check_environment),
        ("dev-agent syntax", check_dev_agent_syntax),
        ("Target repo syntax", check_target_repo_syntax),
        ("Module imports", check_imports),
        ("Graph compilation", check_graph_compilation),
    ]

    for group_name, check_fn in groups:
        print(f"\n  {_bold(group_name)}")
        try:
            check_fn(r)
        except Exception as e:
            r.fail(f"Check group '{group_name}' raised an exception: {e}")

    # ── Summary ────────────────────────────────────────────────────────────────
    print("\n" + "─" * 50)
    total = len(r.passed) + len(r.failed)

    if r.all_passed:
        print(_green(f"✅ All {total} checks passed"))
        if r.warnings:
            print(_yellow(f"   {len(r.warnings)} warning(s) — review above"))
        print(_bold("\n   Zero tokens have been spent. Starting pipeline...\n"))
        return True
    else:
        print(_red(f"❌ {len(r.failed)} check(s) failed out of {total}"))
        print(_red("   Fix the issues above before running. Zero tokens spent.\n"))
        return False


if __name__ == "__main__":
    ok = run_preflight()
    sys.exit(0 if ok else 1)
