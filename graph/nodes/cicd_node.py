"""
graph/nodes/cicd_node.py — Runs automated checks on the developer's changes.

This node has NO LLM call. It runs Python's own tools:
  1. ast.parse()  — syntax check
  2. compile()    — compilation check
  3. Presence check — required symbols still exist

Reads:  state["file_changes"]
Writes: state["cicd_passed"], state["cicd_output"]
"""

import ast

from graph.consts import VERBOSE
from graph.state import DevAgentState

# Symbols that must still be present after any change.
# Add to this list as your target codebase grows.
REQUIRED_SYMBOLS: dict[str, list[str]] = {
    "agent.py": [
        "class BedtimeStoryAgent",
        "def _conductor_node",
        "def run_turn",
        "def get_agent",
        "class StoryState",
    ],
    "app.py": [
        "def main",
    ],
}


def cicd_node(state: DevAgentState) -> DevAgentState:
    if VERBOSE:
        print(f"\n🔧 [cicd_node] Running checks...")

    file_changes = state.get("file_changes", {})
    all_output: list[str] = []
    all_passed = True

    # If the developer produced no valid file changes, fail immediately.
    # An empty file_changes means the LLM output was unparseable or syntactically
    # broken — there is nothing to check and nothing to commit.
    if not file_changes:
        if VERBOSE:
            print("   ❌ No file changes to check — developer produced no valid output")
        return {
            **state,
            "cicd_passed": False,
            "cicd_output": "[NO CHANGES] Developer produced no valid file changes.",
            "error": None,
        }

    for filename, content in file_changes.items():
        if VERBOSE:
            print(f"   Checking {filename}...")

        # Check 1: syntax
        result = _check_syntax(filename, content)
        all_output.append(result["message"])
        if not result["passed"]:
            all_passed = False
            if VERBOSE:
                print(f"   ❌ {result['message']}")
            continue  # no point running further checks on broken syntax
        else:
            if VERBOSE:
                print(f"   ✅ Syntax OK")

        # Check 2: required symbols
        result = _check_required_symbols(filename, content)
        all_output.append(result["message"])
        if not result["passed"]:
            all_passed = False
            if VERBOSE:
                print(f"   ❌ {result['message']}")
        else:
            if VERBOSE:
                print(f"   ✅ Required symbols present")

        # Check 3: compile
        result = _check_compile(filename, content)
        all_output.append(result["message"])
        if not result["passed"]:
            all_passed = False
            if VERBOSE:
                print(f"   ❌ {result['message']}")
        else:
            if VERBOSE:
                print(f"   ✅ Compiles OK")

    full_output = "\n".join(all_output)

    if VERBOSE:
        print(f"\n   {'✅ ALL CHECKS PASSED' if all_passed else '❌ CHECKS FAILED'}")

    return {
        **state,
        "cicd_passed": all_passed,
        "cicd_output": full_output,
        "error": None,
    }


def _check_syntax(filename: str, content: str) -> dict:
    try:
        ast.parse(content)
        return {"passed": True, "message": f"[SYNTAX OK] {filename}"}
    except SyntaxError as e:
        return {
            "passed": False,
            "message": f"[SYNTAX ERROR] {filename} line {e.lineno}: {e.msg}",
        }


def _check_required_symbols(filename: str, content: str) -> dict:
    required = REQUIRED_SYMBOLS.get(filename, [])
    missing = [sym for sym in required if sym not in content]
    if missing:
        return {
            "passed": False,
            "message": f"[REGRESSION] {filename} — missing: {', '.join(missing)}",
        }
    return {
        "passed": True,
        "message": f"[SYMBOLS OK] {filename} — {len(required)} required symbols present",
    }


def _check_compile(filename: str, content: str) -> dict:
    try:
        compile(content, filename, "exec")
        return {"passed": True, "message": f"[COMPILE OK] {filename}"}
    except Exception as e:
        return {"passed": False, "message": f"[COMPILE ERROR] {filename}: {e}"}
