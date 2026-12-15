from langgraph.graph import StateGraph, START, END
from app.agents.state import SchemeState
from app.agents.intake import intake_agent
from app.agents.discovery import discovery_agent
from app.agents.eligibility import eligibility_agent
from app.agents.documents import document_agent
from app.agents.tracking import tracking_agent

def build_graph():
    graph = StateGraph(SchemeState)
    graph.add_node("intake", intake_agent)
    graph.add_node("discovery", discovery_agent)
    graph.add_node("eligibility", eligibility_agent)
    graph.add_node("documents", document_agent)
    graph.add_node("tracking", tracking_agent)

    graph.add_edge(START, "intake")
    graph.add_edge("intake", "discovery")
    graph.add_edge("discovery", "eligibility")
    graph.add_edge("eligibility", "documents")
    graph.add_edge("documents", "tracking")
    graph.add_edge("tracking", END)
    return graph.compile()

scheme_graph = build_graph()

def run_assistance(profile: dict, case_id: str):
    initial: SchemeState = {
        "case_id": case_id,
        "profile": profile,
        "consent": bool(profile.get("consent")),
        "trace": []
    }
    return scheme_graph.invoke(initial)
