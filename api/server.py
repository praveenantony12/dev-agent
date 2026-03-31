"""
api/server.py — FastAPI HTTP server for dev-agent.

ENDPOINTS:
  GET  /health   → liveness check
  POST /run      → submit a story, run the full pipeline, return result

HOW TO TEST LOCALLY:
  PORT=8000 uv run python main.py
  curl -X POST http://localhost:8000/run \
    -H "Content-Type: application/json" \
    -d '{"story": "Add a dark mode toggle to the sidebar"}'
"""

import os
import uuid

from fastapi import FastAPI
from pydantic import BaseModel

from api.runner import run_story

app = FastAPI(
    title="dev-agent",
    description="Autonomous development agent — submit a story, get a PR",
    version="0.1.0",
)


class StoryRequest(BaseModel):
    story: str
    thread_id: str | None = None


class StoryResponse(BaseModel):
    pr_url:     str
    pr_number:  int
    branch_name: str
    tasks:      list[str]
    loop_count: int
    cicd_passed: bool
    error:      str | None = None


@app.get("/")
async def root():
    return {"status": "ok", "service": "dev-agent"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.post("/run", response_model=StoryResponse)
async def run(body: StoryRequest):
    """
    Submit a feature story. The agent will plan, implement, review,
    run CI checks, and open a GitHub PR — then return the result.
    """
    thread_id = body.thread_id or str(uuid.uuid4())
    result = run_story(body.story, thread_id=thread_id)

    return StoryResponse(
        pr_url      = result.get("pr_url", ""),
        pr_number   = result.get("pr_number", 0),
        branch_name = result.get("branch_name", ""),
        tasks       = result.get("tasks", []),
        loop_count  = result.get("loop_count", 0),
        cicd_passed = result.get("cicd_passed", False),
        error       = result.get("error"),
    )


def main():
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
