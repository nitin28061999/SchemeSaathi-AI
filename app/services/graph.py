from langgraph.graph import END, START, StateGraph

from app.agents.discovery import discovery_agent
from app.agents.documents import document_agent
from app.agents.eligibility import eligibility_agent
from app.agents.intake import intake_agent
from app.agents.state import SchemeState
from app.agents.tracking import tracking_agent
from app.services.routing import (
    clarification_agent,
    route_after_intake,
)


def build_graph():
    graph = StateGraph(SchemeState)

    # Register workflow nodes
    graph.add_node("intake", intake_agent)
    graph.add_node("clarification", clarification_agent)
    graph.add_node("discovery", discovery_agent)
    graph.add_node("eligibility", eligibility_agent)
    graph.add_node("documents", document_agent)
    graph.add_node("tracking", tracking_agent)

    # Entry point
    graph.add_edge(START, "intake")

    # Conditional routing after intake
    graph.add_conditional_edges(
        "intake",
        route_after_intake,
        {
            "clarify": "clarification",
            "discover": "discovery",
        },
    )

    # Incomplete profile: ask for missing information and stop
    graph.add_edge("clarification", END)

    # Complete profile: continue through assistance workflow
    graph.add_edge("discovery", "eligibility")
    graph.add_edge("eligibility", "documents")
    graph.add_edge("documents", "tracking")
    graph.add_edge("tracking", END)

    return graph.compile()


scheme_graph = build_graph()


def run_assistance(profile: dict, case_id: str) -> SchemeState:
    initial_state: SchemeState = {
        "case_id": case_id,
        "profile": profile,
        "consent": bool(profile.get("consent")),
        "trace": [],
    }

    return scheme_graph.invoke(initial_state) # pyright: ignore[reportReturnType]
