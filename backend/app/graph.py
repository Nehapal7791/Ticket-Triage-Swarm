"""The multi-agent orchestration as a LangGraph StateGraph (supervisor pattern).

    START -> supervisor --(conditional edge on category)--> billing  -> END
                                                          -> network  -> END
                                                          -> retention-> END

The supervisor node classifies; a conditional edge routes to exactly one bounded
specialist node. Each node wraps our existing agent object -- the deterministic
decision logic and LangChain phrasing live inside the agents, LangGraph only
handles the routing/handoff. This is the modern, market-standard way to express a
supervisor/specialist agent workflow.
"""
from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.base import Specialist
from app.agents.supervisor import Supervisor
from app.models import Category, Ticket, TriageResult


class TriageState(TypedDict, total=False):
    ticket: Ticket
    category: Category
    classified_by: str
    result: TriageResult


def build_triage_graph(supervisor: Supervisor, specialists: dict[Category, Specialist]):
    """Compile the supervisor -> specialist graph once; reuse it per ticket."""

    def supervisor_node(state: TriageState) -> TriageState:
        classification = supervisor.classify(state["ticket"].description)
        return {"category": classification.category, "classified_by": classification.method}

    def make_specialist_node(category: Category):
        def node(state: TriageState) -> TriageState:
            return {"result": specialists[category].handle(state["ticket"])}
        return node

    def route(state: TriageState) -> str:
        return state["category"].value

    graph = StateGraph(TriageState)
    graph.add_node("supervisor", supervisor_node)
    for category in Category:
        graph.add_node(category.value, make_specialist_node(category))
        graph.add_edge(category.value, END)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor", route,
        {c.value: c.value for c in Category},
    )
    return graph.compile()
