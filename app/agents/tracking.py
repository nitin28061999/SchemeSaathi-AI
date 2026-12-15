from app.agents.state import SchemeState

def tracking_agent(state: SchemeState) -> SchemeState:
    steps = [
        "Review the potential matches and the criteria shown for each record.",
        "Confirm missing profile information before relying on an assessment.",
        "Open and verify the official scheme source and current application instructions.",
        "Prepare only the documents explicitly required by the official department.",
        "Record application reference and status manually after applying through an authorised channel."
    ]
    trace = state.get("trace", []) + ["Tracking Agent: prepared a citizen-controlled action plan; no external submission was made."]
    return {"next_steps": steps, "trace": trace}
