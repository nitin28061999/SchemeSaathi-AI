
from app.agents.state import SchemeState
from app.agents.intake import intake_agent
from app.agents.discovery import discovery_agent
from app.agents.eligibility import eligibility_agent
from app.agents.documents import document_agent
from app.agents.tracking import tracking_agent
from app.services.routing import route_after_intake, clarification_agent


def run_assistance(profile: dict, case_id: str) -> SchemeState:
    """
    Local deterministic workflow runner.

    This keeps agent logic testable without importing LangGraph.
    LangGraph remains the planned orchestration implementation.
    """

    state: SchemeState = {
        "case_id": case_id,
        "profile": profile,
        "consent": bool(profile.get("consent")),
        "trace": []
    }

    # Stage 1: Intake
    state.update(intake_agent(state))

    # Stage 2: Conditional routing
    decision = route_after_intake(state)

    if decision == "clarify":
        state.update(clarification_agent(state))
        return state

    # Stage 3: Discovery
    state.update(discovery_agent(state))

    # Stage 4: Eligibility
    state.update(eligibility_agent(state))

    # Stage 5: Documents
    state.update(document_agent(state))

    # Stage 6: Citizen-controlled tracking
    state.update(tracking_agent(state))

    return state
