"""
graph/consts.py — Constants for the dev-agent graph.
"""

import os

from dotenv import load_dotenv

load_dotenv()

# ── API keys ───────────────────────────────────────────────────────────────────
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_OWNER = os.environ.get("GITHUB_OWNER", "")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "")

# ── LLM models ─────────────────────────────────────────────────────────────────
# Three tiers to balance quality vs daily token budget:
#
#   MODEL_FAST   — small, cheap, ~8B params. Good for planning and reviewing
#                  where the task is structured and the output is small JSON.
#                  Uses far fewer tokens per call.
#
#   MODEL_NAME   — large, high quality. Used only for the developer node
#                  which needs the most reasoning to produce correct code.
#
#   MODEL_REVIEW — reviewer model. Defaults to the fast model since the
#                  reviewer just needs to output {"approved": true/false}.
#                  Override to MODEL_NAME in .env for higher review quality.
#
# On Groq free tier (100K tokens/day) using llama-3.1-8b-instant for planning
# and reviewing saves ~60% of your daily budget for the developer calls.

MODEL_FAST = os.environ.get("MODEL_FAST", "llama-3.1-8b-instant")
MODEL_NAME = os.environ.get("MODEL_NAME", "llama-3.3-70b-versatile")
MODEL_REVIEW = os.environ.get("MODEL_REVIEW", "llama-3.1-8b-instant")

MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "4096"))
TEMPERATURE = float(os.environ.get("TEMPERATURE", "0.2"))

# ── Repo ───────────────────────────────────────────────────────────────────────
REPO_PATH = os.environ.get("REPO_PATH", "")
BASE_BRANCH = os.environ.get("BASE_BRANCH", "main")

# ── Loop control ───────────────────────────────────────────────────────────────
MAX_LOOP_ITERATIONS = int(os.environ.get("MAX_LOOP_ITERATIONS", "3"))

# ── Developer experience ───────────────────────────────────────────────────────
VERBOSE = os.environ.get("VERBOSE", "true").lower() == "true"

# ── Node name constants ────────────────────────────────────────────────────────
PLANNER_NODE = "planner_node"
DEVELOPER_NODE = "developer_node"
REVIEWER_NODE = "reviewer_node"
CICD_NODE = "cicd_node"
PR_NODE = "pr_node"

# ── Allowlist of files the developer may modify ────────────────────────────────
ALLOWED_FILES = ["agent.py"]
