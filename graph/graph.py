"""
graph/graph.py — Builds and compiles the dev-agent StateGraph.

THE PIPELINE:
  planner → developer → reviewer ──→ cicd → pr → END
                  ↑         │
                  └─ retry ─┘ (if not approved and loop_count < MAX)
                  ↑
                  └─ retry ─── cicd (if not passed and loop_count < MAX)

THIS FILE IS PURE STRUCTURE.
  No logic, no LLM calls, no routing decisions.
  All of those live in their respective chain/node/routing files.
"""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from graph.consts import (
    CICD_NODE,
    DEVELOPER_NODE,
    PLANNER_NODE,
    PR_NODE,
    REVIEWER_NODE,
)
from graph.edges.routing import route_after_cicd, route_after_reviewer
from graph.nodes.cicd_node import cicd_node
from graph.nodes.developer_node import developer_node
from graph.nodes.planner_node import planner_node
from graph.nodes.pr_node import pr_node
from graph.nodes.reviewer_node import reviewer_node
from graph.state import DevAgentState


def build_graph():
    """
    Constructs and compiles the dev-agent graph.
    Returns a compiled LangGraph app ready for .invoke() calls.
    """
    graph = StateGraph(DevAgentState)

    # ── Nodes ──────────────────────────────────────────────────────────────────
    graph.add_node(PLANNER_NODE,   planner_node)
    graph.add_node(DEVELOPER_NODE, developer_node)
    graph.add_node(REVIEWER_NODE,  reviewer_node)
    graph.add_node(CICD_NODE,      cicd_node)
    graph.add_node(PR_NODE,        pr_node)

    # ── Entry ──────────────────────────────────────────────────────────────────
    graph.set_entry_point(PLANNER_NODE)

    # ── Fixed edges ────────────────────────────────────────────────────────────
    graph.add_edge(PLANNER_NODE,   DEVELOPER_NODE)
    graph.add_edge(DEVELOPER_NODE, REVIEWER_NODE)
    graph.add_edge(PR_NODE,        END)

    # ── Conditional edges ──────────────────────────────────────────────────────
    graph.add_conditional_edges(
        REVIEWER_NODE,
        route_after_reviewer,
        {
            DEVELOPER_NODE: DEVELOPER_NODE,  # retry
            "cicd_node":    CICD_NODE,       # proceed
        },
    )

    graph.add_conditional_edges(
        CICD_NODE,
        route_after_cicd,
        {
            DEVELOPER_NODE: DEVELOPER_NODE,  # retry
            PR_NODE:        PR_NODE,         # proceed
        },
    )

    # ── Compile ────────────────────────────────────────────────────────────────
    return graph.compile(checkpointer=MemorySaver())
