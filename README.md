# dev-agent

An autonomous development agent built on LangGraph.

Give it a feature story. It plans the tasks, writes the code, reviews it,
runs CI checks, and opens a GitHub PR — then stops and waits for you to merge.

---

## The pipeline

```
story → planner → developer → reviewer → cicd → pr → [human merges]
                      ↑            |
                      └── retry ───┘  (up to MAX_LOOP_ITERATIONS times)
                      ↑
                      └── retry ─── cicd
```

---

## Project structure

```
dev-agent/
├── main.py                              ← entry point
├── pyproject.toml
│
├── graph/
│   ├── state.py                         ← DevAgentState TypedDict
│   ├── consts.py                        ← all constants
│   ├── graph.py                         ← StateGraph wiring
│   ├── nodes/
│   │   ├── planner_node.py              ← story → task list
│   │   ├── developer_node.py            ← tasks → code changes + git branch
│   │   ├── reviewer_node.py             ← code review
│   │   ├── cicd_node.py                 ← syntax + symbol + compile checks
│   │   ├── pr_node.py                   ← commit + push + open GitHub PR
│   │   └── test_nodes.py               ← node error-contract tests
│   ├── edges/
│   │   └── routing.py                   ← all routing decisions
│   └── chains/
│       ├── llm_chain.py                 ← base LLM wrapper
│       ├── planner_chain.py             ← LLM: story → tasks
│       ├── developer_chain.py           ← LLM: tasks → file changes
│       ├── reviewer_chain.py            ← LLM: review code changes
│       ├── pr_chain.py                  ← GitHub API: commit + push + PR
│       └── tests/
│           ├── test_planner_chain.py
│           └── test_reviewer_chain.py
│
├── api/
│   ├── runner.py                        ← run_story(story) — public API
│   └── server.py                        ← FastAPI: POST /run
│
└── tests/
    ├── conftest.py
    ├── test_routing.py                  ← routing unit tests
    ├── test_graph.py                    ← pipeline integration tests
    └── test_server.py                   ← HTTP endpoint tests
```

---

## Setup

```bash
cd dev-agent
```

```bash
uv sync --group dev
```

```bash
cp .env.example .env
```

Open `.env` and set:
- `GROQ_API_KEY` — from https://console.groq.com
- `REPO_PATH` — absolute path to the repo the agent will modify
- `GITHUB_TOKEN` — from https://github.com/settings/tokens (repo scope)
- `GITHUB_OWNER` / `GITHUB_REPO` — your GitHub username and repo name

---

## Running

```bash
uv run python main.py
```

```bash
uv run python main.py --story "Add a dark mode toggle to the Streamlit sidebar"
```

# Phase 1 — does the planner understand the story and produce sensible tasks?
```bash
uv run python main.py --phase 1
```

# Phase 2 — does the developer actually change the right file content?
```bash
uv run python main.py --phase 2
```

# Phase 3 — does the reviewer approve, or does it have feedback?
```bash
uv run python main.py --phase 3
```

# Phase 4 — do the CI/CD checks pass on the generated code?
```bash
uv run python main.py --phase 4
```

# Phase 5 — full run: creates git branch + opens GitHub PR
```bash
uv run python main.py --phase 5
```

---

## Testing

```bash
uv run pytest -v -m unit
```

```bash
uv run pytest -v
```

# Check everything is ready before committing to a run
```bash
uv run python preflight.py
```

# It's also part of the test suite now
```bash
uv run pytest tests/test_preflight.py -v
uv run pytest -v -m unit   # runs alongside all other unit tests
```

---

## What to update for each new target project

1. `graph/consts.py` → update `ALLOWED_FILES` with the files the agent can modify
2. `graph/nodes/cicd_node.py` → update `REQUIRED_SYMBOLS` with key functions to preserve
3. `.env` → update `REPO_PATH`, `GITHUB_OWNER`, `GITHUB_REPO`
