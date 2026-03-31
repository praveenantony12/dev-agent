"""
graph/chains/reviewer_chain.py — Reviews code changes against the task list.

WHAT THIS CHAIN DOES:
  Compares the developer's changes against:
    1. The task list — did every task get implemented?
    2. The original file — were any existing functions accidentally removed?
    3. Code quality — obvious bugs, syntax issues, consistency

  Returns (approved: bool, feedback: str).
  Empty feedback means approved. Specific feedback goes back to the developer.

WHY THE PROMPT IS SO EXPLICIT ABOUT JSON:
  LLMs default to prose when asked to "review" something — it's what
  reviewers naturally do. The prompt must be extremely explicit that
  the ONLY acceptable output is JSON, and the parser must handle the
  case where the LLM ignores that instruction anyway.
"""

import json
import re
from pathlib import Path

from graph.chains.llm_chain import call_llm
from graph.consts import REPO_PATH, VERBOSE

# Very explicit — prose reviews break the parser
_SYSTEM = """You are a code reviewer. Your ONLY job is to output valid JSON.

DO NOT write any explanation, prose, or narrative.
DO NOT start with "Based on..." or "I will review..." or any other text.
OUTPUT ONLY THIS JSON FORMAT AND NOTHING ELSE:

If changes are correct:
{"approved": true, "feedback": ""}

If there are issues:
{"approved": false, "feedback": "ONE specific sentence describing exactly what is wrong"}

RULES:
- Your entire response must start with { and end with }
- The feedback must be ONE sentence maximum, very specific
- Reference exact strings or line numbers when pointing out issues
- Do not write multiple sentences in feedback"""


def run_reviewer(
    tasks: list[str],
    file_changes: dict[str, str],
) -> tuple[bool, str]:
    """
    Args:
        tasks:        What was supposed to be implemented.
        file_changes: What the developer actually produced.

    Returns:
        (approved: bool, feedback: str)
    """
    if not file_changes:
        return False, "No file changes were provided by the developer."

    tasks_formatted = "\n".join(f"{i+1}. {t}" for i, t in enumerate(tasks))
    diff_context = _build_diff_context(file_changes)

    user_prompt = (
        "TASKS THAT WERE SUPPOSED TO BE IMPLEMENTED:\n"
        f"{tasks_formatted}\n\n"
        "CODE CHANGES MADE BY THE DEVELOPER:\n"
        f"{diff_context}\n\n"
        "OUTPUT ONLY JSON. Start your response with { and end with }.\n"
        'Example: {"approved": true, "feedback": ""}'
    )

    raw = call_llm(
        system=_SYSTEM,
        user=user_prompt,
        temperature=0.0,  # zero — we want deterministic JSON, not creative prose
        max_tokens=300,  # a JSON review needs very few tokens
    )

    approved, feedback = _parse_review(raw)

    if VERBOSE:
        if approved:
            print("   ✅ Reviewer approved")
        else:
            print(f"   ❌ Reviewer rejected: {feedback}")

    return approved, feedback


def _build_diff_context(file_changes: dict[str, str]) -> str:
    """Build a readable context showing original vs new content."""
    parts: list[str] = []
    for filename, new_content in file_changes.items():
        original = _read_original(filename)
        parts.append(
            f"=== {filename} ===\n"
            f"--- ORIGINAL (first 1500 chars) ---\n{original[:1500]}\n\n"
            f"+++ NEW (first 1500 chars) ---\n{new_content[:1500]}"
        )
    return "\n\n".join(parts)


def _read_original(filename: str) -> str:
    """Read the original file from git main branch if possible."""
    if not REPO_PATH:
        return "(REPO_PATH not set)"
    try:
        import git

        repo = git.Repo(REPO_PATH)
        return repo.git.show(f"main:{filename}")
    except Exception:
        pass
    path = Path(REPO_PATH) / filename
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "(original not available)"


def _parse_review(raw: str) -> tuple[bool, str]:
    """
    Parse the reviewer response.

    Handles three cases:
      1. Clean JSON:  {"approved": true, "feedback": "..."}
      2. JSON buried in prose: extract the {...} block
      3. Pure prose with no JSON: infer approval from keywords
    """
    text = raw.strip()

    # Strip markdown fences if present
    if text.startswith("```"):
        lines = text.split("\n")
        inner = [l for l in lines[1:] if not l.strip().startswith("```")]
        text = "\n".join(inner).strip()

    # Case 1: try clean JSON parse on the whole response
    try:
        data = json.loads(text)
        return bool(data.get("approved", False)), str(data.get("feedback", "")).strip()
    except (json.JSONDecodeError, ValueError):
        pass

    # Case 2: extract the first {...} block from prose
    match = re.search(r"\{[^{}]+\}", text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            return (
                bool(data.get("approved", False)),
                str(data.get("feedback", "")).strip(),
            )
        except (json.JSONDecodeError, ValueError):
            pass

    # Case 3: the LLM wrote pure prose — infer from content
    if VERBOSE:
        print(f"   ⚠️  Reviewer returned prose — inferring decision from content")

    lower = text.lower()

    # Strong approval signals
    approval_phrases = [
        "approved",
        "looks good",
        "lgtm",
        "correctly implemented",
        "changes are correct",
        "implementation is correct",
        "tasks have been",
        "all tasks",
        "successfully updated",
        "sentence limit of 7 to 8",  # specific to common sentence-count reviews
        "seven or eight",
    ]

    # Strong rejection signals
    rejection_phrases = [
        "not implemented",
        "missing",
        "incorrect",
        "wrong",
        "still says",
        "should be",
        "needs to be changed",
        "failed",
        "error",
        "broken",
    ]

    approval_score = sum(1 for p in approval_phrases if p in lower)
    rejection_score = sum(1 for p in rejection_phrases if p in lower)

    if approval_score > rejection_score:
        # Prose review was positive — approve and summarise feedback as empty
        if VERBOSE:
            print(
                f"   ℹ️  Inferred APPROVED (score: +{approval_score} -{rejection_score})"
            )
        return True, ""
    else:
        # Extract the most useful sentence from the prose as feedback
        sentences = [s.strip() for s in re.split(r"[.!?]", text) if len(s.strip()) > 20]
        feedback = sentences[0] if sentences else text[:200]
        if VERBOSE:
            print(
                f"   ℹ️  Inferred REJECTED (score: +{approval_score} -{rejection_score})"
            )
        return False, feedback
