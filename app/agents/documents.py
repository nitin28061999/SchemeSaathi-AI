
from app.agents.state import SchemeState


def document_agent(state: SchemeState) -> SchemeState:
    schemes = state.get("schemes", [])
    matches = state.get("matches", [])

    eligible_ids = {
        match["scheme_id"]
        for match in matches
        if match["assessment"] in {
            "potentially_eligible",
            "insufficient_information"
        }
    }

    docs = []

    for scheme in schemes:
        if scheme["scheme_id"] in eligible_ids:
            docs.extend(scheme.get("documents", []))

    # Preserve order and remove duplicates
    docs = list(dict.fromkeys(docs))

    trace = state.get("trace", []) + [
        "Document Agent: prepared a preliminary checklist "
        "for potentially relevant schemes."
    ]

    return {
        "document_checklist": docs,
        "trace": trace
    }
