"""
graph/chains/developer_chain.py — Implements code changes as find-and-replace pairs.

KEY INSIGHT: Multi-line strings in source code are fragile to match.
The planner quotes a fragment it sees in context, but the real file may have
different indentation, trailing spaces, or escape sequences. This chain
uses a normalised fallback search when exact match fails.
"""

import ast
import json
import re
from pathlib import Path

from graph.chains.llm_chain import call_llm
from graph.consts import ALLOWED_FILES, MODEL_NAME, REPO_PATH, VERBOSE

_SYSTEM = """You are an expert Python developer making precise code changes.

Given source code and tasks, return find-and-replace pairs.

OUTPUT — return ONLY this JSON, nothing else, no markdown fences:
{
  "filename": "agent.py",
  "changes": [
    {"find": "exact text to find verbatim", "replace": "exact replacement text"}
  ]
}

STRICT RULES:
- "find" must be a SHORT phrase (one line max, under 80 chars) that uniquely
  identifies the location — do NOT quote entire paragraphs or multi-line blocks
- "replace" contains only the changed portion, preserving surrounding context
- Do NOT add or remove newlines, do NOT change indentation
- Do NOT add new function parameters or restructure code
- Your response must start with { and end with }
- CRITICAL JSON RULES: Do NOT use backslash escapes inside string values
  unless they are standard JSON escapes (\\n \\t \\\\ \\"). Use a plain
  apostrophe — write: they're  NOT: they\\'re. Never write \\s \\e \\a or
  any other non-standard escape. When in doubt, avoid backslashes entirely."""


def run_developer(
    tasks: list[str],
    review_feedback: str = "",
    cicd_output: str = "",
    loop_count: int = 0,
) -> dict[str, str]:
    source_content, _ = _read_primary_file()
    if not source_content:
        if VERBOSE:
            print("   ⚠️  No source file found at REPO_PATH")
        return {}

    tasks_formatted = "\n".join(f"{i+1}. {t}" for i, t in enumerate(tasks))

    retry_context = ""
    if loop_count > 0:
        parts = []
        if review_feedback:
            parts.append(f"Previous reviewer feedback: {review_feedback}")
        if cicd_output:
            parts.append(f"Previous CI/CD errors:\n{cicd_output}")
        if parts:
            retry_context = (
                f"\n\nThis is retry #{loop_count}. Address these issues:\n"
                + "\n".join(parts)
                + "\nIMPORTANT: Each 'find' string must be SHORT (one line, under 80 chars). "
                "Quote only a unique key phrase, not entire paragraphs."
            )

    filename = ALLOWED_FILES[0]
    user_prompt = (
        f"File: {filename}\n\n"
        f"Source code:\n{source_content}\n\n"
        f"Tasks:\n{tasks_formatted}"
        f"{retry_context}\n\n"
        "Return ONLY JSON. Each 'find' must be a short unique phrase (one line). "
        "Start with {{ and end with }}. No markdown. "
        "Use plain apostrophes in strings — never backslash-escape them."
    )

    raw = call_llm(
        system=_SYSTEM,
        user=user_prompt,
        temperature=0.0,
        max_tokens=1500,
        model=MODEL_NAME,
    )

    changes = _parse_changes(raw)
    if not changes:
        return {}

    return _apply_changes(filename, source_content, changes)


def _read_primary_file() -> tuple[str, Path | None]:
    if not REPO_PATH:
        return "", None
    for filename in ALLOWED_FILES:
        path = Path(REPO_PATH) / filename
        if path.exists():
            return path.read_text(encoding="utf-8"), path
    return "", None


def _parse_changes(raw: str) -> list[dict]:
    text = raw.strip()

    if text.startswith("```"):
        lines = text.split("\n")
        inner = []
        for line in lines[1:]:
            if line.strip().startswith("```"):
                break
            inner.append(line)
        text = "\n".join(inner).strip()

    text = _fix_literal_newlines_in_json(text)
    text = _fix_invalid_escapes_in_json(text)

    try:
        data = json.loads(text)
        changes = data.get("changes", [])
        if isinstance(changes, list):
            valid = [
                c
                for c in changes
                if isinstance(c, dict)
                and isinstance(c.get("find"), str)
                and isinstance(c.get("replace"), str)
                and c["find"]
            ]
            if VERBOSE and len(valid) != len(changes):
                print(f"   ⚠️  Dropped {len(changes) - len(valid)} malformed entries")
            return valid
    except (json.JSONDecodeError, ValueError) as e:
        if VERBOSE:
            print(f"   ⚠️  JSON parse failed: {e}")
            print(f"   Raw (first 400 chars): {raw[:400]}")
    return []


def _fix_literal_newlines_in_json(text: str) -> str:
    """Replace literal newlines inside JSON string values with \\n."""
    result = []
    in_string = False
    escaped = False
    for char in text:
        if escaped:
            result.append(char)
            escaped = False
        elif char == chr(92) and in_string:
            result.append(char)
            escaped = True
        elif char == '"':
            in_string = not in_string
            result.append(char)
        elif char == "\n" and in_string:
            result.append(r"\n")
        else:
            result.append(char)
    return "".join(result)


def _fix_invalid_escapes_in_json(text: str) -> str:
    """
    Fix invalid JSON escape sequences produced by the LLM inside string values.

    Valid JSON escapes: \\" \\\\ \\/ \\b \\f \\n \\r \\t \\uXXXX
    Everything else (e.g. \\' \\s \\e \\a) is illegal and breaks json.loads.
    Strategy: walk the text char-by-char; when inside a string, if we see a
    backslash followed by a character that is NOT a valid JSON escape leader,
    drop the backslash (e.g. \\' → ', \\s → s).
    """
    VALID_ESCAPES = set('"\\\/bfnrtu')
    result = []
    in_string = False
    i = 0
    while i < len(text):
        char = text[i]
        if char == '"' and not _is_escaped(result):
            in_string = not in_string
            result.append(char)
            i += 1
        elif char == "\\" and in_string:
            next_char = text[i + 1] if i + 1 < len(text) else ""
            if next_char in VALID_ESCAPES:
                # Keep the valid escape as-is
                result.append(char)
                result.append(next_char)
                i += 2
            else:
                # Invalid escape — drop the backslash, keep the character
                result.append(next_char)
                i += 2
        else:
            result.append(char)
            i += 1
    return "".join(result)


def _is_escaped(result: list) -> bool:
    """Check if the current position is preceded by an odd number of backslashes."""
    count = 0
    for ch in reversed(result):
        if ch == "\\":
            count += 1
        else:
            break
    return count % 2 == 1


def _apply_changes(
    filename: str,
    original: str,
    changes: list[dict],
) -> dict[str, str]:
    content = original
    applied = 0

    for change in changes:
        find = change["find"]
        replace = change["replace"]

        # ── Strategy 1: exact match ────────────────────────────────────────
        if find in content:
            if _changes_indentation(find, replace):
                if VERBOSE:
                    print(f"   ⚠️  Rejected — alters indentation: '{find[:40]}'")
                continue
            count = content.count(find)
            content = content.replace(find, replace)
            applied += 1
            if VERBOSE:
                fp = find[:60].replace("\n", "\\n")
                rp = replace[:60].replace("\n", "\\n")
                print(f"   🔄 [{count}x] exact: '{fp}' → '{rp}'")
            continue

        # ── Strategy 2: normalised whitespace match ────────────────────────
        # The LLM may quote a fragment with different spacing than the file.
        # Collapse internal whitespace runs to a single space and try again.
        find_norm = re.sub(r"\s+", " ", find).strip()
        content_norm = re.sub(r"\s+", " ", content)

        if find_norm in content_norm:
            # Find the real span in the original content
            match = re.search(re.escape(find_norm).replace(r"\ ", r"\s+"), content)
            if match:
                real_find = match.group(0)
                content = content.replace(real_find, replace, 1)
                applied += 1
                if VERBOSE:
                    fp = find[:60].replace("\n", "\\n")
                    rp = replace[:60].replace("\n", "\\n")
                    print(f"   🔄 [norm] '{fp}' → '{rp}'")
                continue

        if VERBOSE:
            preview = find[:70].replace("\n", "\\n")
            print(f"   ⚠️  Not found (exact or normalised): '{preview}'")

    if applied == 0:
        if VERBOSE:
            print("   ⚠️  No changes successfully applied")
        return {}

    if VERBOSE:
        print(f"   ✅ Applied {applied}/{len(changes)} change(s)")

    return {filename: content}


def _changes_indentation(find: str, replace: str) -> bool:
    find_lines = find.split("\n")
    replace_lines = replace.split("\n")
    if len(find_lines) != len(replace_lines):
        return False
    for fl, rl in zip(find_lines, replace_lines):
        if (len(fl) - len(fl.lstrip())) != (len(rl) - len(rl.lstrip())):
            return True
    return False
