"""
graph/chains/planner_chain.py — Breaks a feature story into a task list.

MODEL CHOICE:
  Uses MODEL_NAME (70B) not MODEL_FAST (8B).

  The planner has to understand the semantic intent of a complex story
  and map it to specific code changes. An 8B model pattern-matches on
  superficial word similarity and produces trivial cosmetic tasks.
  The 70B model understands that "3-act arc with 8-10 sentences" means
  the narrative prompt strings need replacing, not word-swapping.

  The planner only runs once per pipeline so the token cost is small.
"""

import json
import re
from pathlib import Path

from graph.chains.llm_chain import call_llm
from graph.consts import ALLOWED_FILES, MODEL_NAME, REPO_PATH, VERBOSE

_SYSTEM = """You are a senior developer analysing a feature request for a storytelling app.

Your job: identify which PROMPT STRINGS in the source code need to change
to implement the story requirements, and state the replacement text.

WHAT TO LOOK FOR:
  - Story structure instructions (number of segments, arc, characters)
  - Sentence count or length constraints
  - Tone and style directives
  - Narrative style descriptions

WHAT TO IGNORE:
  - Variable names, function signatures, class definitions
  - Logic and control flow
  - Cosmetic word differences (young/kids, friend/child) unless they
    directly affect the story output

FORMAT (output ONLY this JSON, no explanation, no markdown):
{"tasks": [
  "In <constant/method>, change '<exact current text>' to '<exact new text>'"
]}

RULES:
- Maximum 4 tasks
- The 'exact current text' must appear VERBATIM in the source
- For long replacements, quote just enough to uniquely identify the string
  then describe the full replacement clearly
- If the story requires replacing an entire instruction block, say so explicitly
- Output ONLY the JSON"""


def run_planner(story: str) -> list[str]:
    source_context = _read_source_files()

    user_prompt = (
        f"Feature story:\n{story}\n\n"
        f"Source code:\n{source_context}\n\n"
        "Which prompt strings in the source need changing to implement this story? "
        "Output ONLY JSON: "
        "{\"tasks\": [\"In <location>, change '<exact text>' to '<new text>'\", ...]}"
    )

    raw = call_llm(
        system=_SYSTEM,
        user=user_prompt,
        temperature=0.1,
        max_tokens=1500,
        model=MODEL_NAME,  # 70B — needed for semantic understanding
    )

    tasks = _parse_tasks(raw)

    if VERBOSE:
        print(f"✅ {len(tasks)} tasks generated:")
        for i, t in enumerate(tasks, 1):
            print(f"   {i}. {t}")

    return tasks


def _read_source_files() -> str:
    if not REPO_PATH:
        return "(REPO_PATH not set)"

    repo = Path(REPO_PATH)
    parts: list[str] = []

    for filename in ALLOWED_FILES:
        path = repo / filename
        if path.exists():
            content = path.read_text(encoding="utf-8")
            if len(content) > 5000:
                content = content[:5000] + "\n... (truncated)"
            parts.append(f"--- {filename} ---\n{content}")
        else:
            if VERBOSE:
                print(f"   ⚠️  {filename} not found at {path}")

    return "\n\n".join(parts) if parts else "(no source files found)"


def _parse_tasks(raw: str) -> list[str]:
    """
    Parse task list, handling clean JSON, truncated JSON, and plain text.
    """
    text = raw.strip()

    # Strip markdown fences
    if text.startswith("```"):
        lines = text.split("\n")
        inner = []
        for line in lines[1:]:
            if line.strip().startswith("```"):
                break
            inner.append(line)
        text = "\n".join(inner).strip()

    # Case 1: clean JSON
    try:
        data = json.loads(text)
        tasks = data.get("tasks", [])
        if isinstance(tasks, list) and tasks:
            return [str(t) for t in tasks]
    except (json.JSONDecodeError, ValueError):
        pass

    # Case 2: repair truncated JSON (hit token limit before closing brackets)
    for suffix in ["]}", '"]}', '"]}', "]}"]:
        try:
            data = json.loads(text + suffix)
            tasks = data.get("tasks", [])
            if isinstance(tasks, list) and tasks:
                if VERBOSE:
                    print(f"   ℹ️  Repaired truncated JSON")
                return [str(t) for t in tasks]
        except (json.JSONDecodeError, ValueError):
            continue

    # Case 3: regex extraction of complete task strings
    matches = re.findall(r'"(In [^"]{10,})"', text)
    if matches:
        if VERBOSE:
            print(f"   ℹ️  Used regex extraction for {len(matches)} task(s)")
        return matches

    if VERBOSE:
        print(f"   ⚠️  All parse strategies failed. Raw: {raw[:300]}")
    return []
