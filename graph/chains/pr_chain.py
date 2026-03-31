"""
graph/chains/pr_chain.py — Commits, pushes, and creates a GitHub PR.
"""

from pathlib import Path

import requests

from graph.consts import (
    BASE_BRANCH,
    GITHUB_OWNER,
    GITHUB_REPO,
    GITHUB_TOKEN,
    REPO_PATH,
    VERBOSE,
)

GITHUB_API = "https://api.github.com"


def run_pr(
    branch_name: str,
    story: str,
    tasks: list[str],
    cicd_output: str,
    loop_count: int,
) -> tuple[str, int, str | None]:
    """
    Commit, push, and open a GitHub PR.
    Returns (pr_url, pr_number, error).
    """
    commit_error = _commit_and_push(branch_name, story)
    if commit_error:
        return "", 0, commit_error

    if not GITHUB_TOKEN:
        manual_url = (
            f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}" f"/compare/{branch_name}"
        )
        if VERBOSE:
            print(f"   ⚠️  GITHUB_TOKEN not set. Create PR manually: {manual_url}")
        return "", 0, f"GITHUB_TOKEN not set. Create PR manually: {manual_url}"

    title = _build_title(story)
    body = _build_body(story, tasks, cicd_output, loop_count, branch_name)
    return _create_pr(branch_name, title, body)


def _commit_and_push(branch_name: str, story: str) -> str | None:
    """Stage, commit, and push. Returns error string or None on success."""
    try:
        import git

        repo = git.Repo(REPO_PATH)

        # ── Stash any untracked/unstaged changes before switching ──────────
        if repo.is_dirty(untracked_files=False):
            repo.git.stash("push", "-m", "dev-agent stash before pr push")
            if VERBOSE:
                print("   📦 Stashed uncommitted changes before PR push")

        # ── Get onto the feature branch ────────────────────────────────────
        if repo.active_branch.name != branch_name:
            repo.git.checkout(branch_name)

        # ── Check whether this branch has any commits ahead of main ────────
        ahead_count = int(
            repo.git.rev_list("--count", f"{BASE_BRANCH}..{branch_name}").strip()
        )

        if ahead_count == 0:
            # Branch has no commits ahead of main — nothing to PR.
            # This means the developer never successfully committed any changes.
            return (
                f"Branch '{branch_name}' has no commits ahead of '{BASE_BRANCH}'. "
                "The developer did not produce any committable file changes. "
                "Check the developer/reviewer output above for the root cause."
            )

        if VERBOSE:
            print(f"   ℹ️  Branch is {ahead_count} commit(s) ahead of {BASE_BRANCH}")

        # ── Push to remote ─────────────────────────────────────────────────
        repo.git.push("origin", branch_name, "--set-upstream")
        if VERBOSE:
            print(f"   🚀 Pushed {branch_name} to origin")

        return None

    except ImportError:
        return "gitpython not installed. Run: uv add gitpython"
    except Exception as e:
        return f"Git operation failed: {e}"


def _create_pr(head: str, title: str, body: str) -> tuple[str, int, str | None]:
    url = f"{GITHUB_API}/repos/{GITHUB_OWNER}/{GITHUB_REPO}/pulls"
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload = {"title": title, "body": body, "head": head, "base": BASE_BRANCH}

    if VERBOSE:
        print(f"   📡 POST /repos/{GITHUB_OWNER}/{GITHUB_REPO}/pulls")

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=15)

        if resp.status_code == 201:
            data = resp.json()
            if VERBOSE:
                print(f"   ✅ PR #{data['number']}: {data['html_url']}")
            return data["html_url"], data["number"], None

        if resp.status_code == 422:
            errors = resp.json().get("errors", [])
            if any("already exists" in str(e).lower() for e in errors):
                return _find_existing_pr(head)
            return "", 0, f"GitHub 422: {resp.text[:300]}"

        return "", 0, f"GitHub {resp.status_code}: {resp.text[:300]}"

    except requests.exceptions.Timeout:
        return "", 0, "GitHub API timed out"
    except Exception as e:
        return "", 0, f"GitHub API error: {e}"


def _find_existing_pr(head: str) -> tuple[str, int, str | None]:
    url = f"{GITHUB_API}/repos/{GITHUB_OWNER}/{GITHUB_REPO}/pulls"
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    try:
        resp = requests.get(
            url,
            headers=headers,
            params={"head": f"{GITHUB_OWNER}:{head}", "state": "open"},
            timeout=15,
        )
        if resp.status_code == 200 and resp.json():
            pr = resp.json()[0]
            return pr["html_url"], pr["number"], None
    except Exception:
        pass
    return "", 0, "PR already exists but could not retrieve its URL"


def _build_title(story: str) -> str:
    clean = story.strip().rstrip(".")
    return clean[:72] + "..." if len(clean) > 72 else clean


def _build_body(
    story: str,
    tasks: list[str],
    cicd_output: str,
    loop_count: int,
    branch: str,
) -> str:
    tasks_md = "\n".join(f"- {t}" for t in tasks) or "- (none recorded)"
    ci_section = ""
    if cicd_output:
        truncated = cicd_output[:600] + ("..." if len(cicd_output) > 600 else "")
        ci_section = f"\n## CI/CD output\n\n```\n{truncated}\n```"

    return f"""## Story

{story}

## Changes

{tasks_md}

## How this was generated

- **Planner** decomposed the story into {len(tasks)} tasks
- **Developer** implemented the changes ({loop_count} iteration(s))
- **Reviewer** approved the code
- **CI/CD** checks passed
- **dev-agent** opened this PR automatically
{ci_section}

---
*Branch: `{branch}`*"""
