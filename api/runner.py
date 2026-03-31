"""
api/runner.py — Public invocation interface for the dev-agent graph.

The single place that knows how to invoke the graph.
Both main.py and the test suite call run_story() from here.
"""

import uuid

from IPython.display import Image, display

from graph.graph import build_graph
from graph.state import DevAgentState

_app = build_graph()
display(Image(_app.get_graph().draw_mermaid_png()))


def run_story(story: str, thread_id: str | None = None) -> DevAgentState:
    """
    Invoke the full dev-agent pipeline for a given story.

    Args:
        story:     The feature story / description of what to implement.
        thread_id: Optional conversation thread identifier.

    Returns:
        Final DevAgentState. Key fields to check:
          result["pr_url"]    — GitHub PR URL if created
          result["pr_number"] — PR number
          result["error"]     — set if something went wrong
    """
    if thread_id is None:
        thread_id = str(uuid.uuid4())

    initial_state: DevAgentState = {
        "story": story,
        "tasks": [],
        "branch_name": "",
        "file_changes": {},
        "review_feedback": "",
        "review_approved": False,
        "cicd_passed": False,
        "cicd_output": "",
        "pr_url": "",
        "pr_number": 0,
        "loop_count": 0,
        "error": None,
    }

    config = {"configurable": {"thread_id": thread_id}}
    return _app.invoke(initial_state, config=config)
