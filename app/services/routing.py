
from app.agents.state import SchemeState


def route_after_intake(state: SchemeState) -> str:
    """
    Decide whether the workflow can continue to discovery.
    """

    if not state.get("profile_complete", False):
        return "clarify"

    return "discover"


def clarification_agent(state: SchemeState) -> SchemeState:
    """
    Prepare a response asking the citizen for missing information.
    """

    missing = state.get("missing_information", [])

    next_steps = [
        f"Please provide: {field}."
        for field in missing
    ]

    trace = state.get("trace", []) + [
        "Clarification Agent: paused scheme discovery "
        "because required profile information is missing."
    ]

    return {
        "next_steps": next_steps,
        "summary": (
            "Please provide the missing profile information "
            "before we search for relevant schemes."
        ),
        "trace": trace
    }
