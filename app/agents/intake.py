
from app.agents.state import SchemeState


def intake_agent(state: SchemeState) -> SchemeState:
    profile = state.get("profile", {})

    # Information required for basic scheme discovery.
    required_fields = {
        "state": "State or union territory",
        "occupation": "Occupation",
        "age": "Age",
    }

    missing = []

    for field, label in required_fields.items():
        value = profile.get(field)

        if value is None or value == "":
            missing.append(label)

    # Useful information, but not universally mandatory.
    recommended_fields = {
        "annual_income_inr": "Annual household income",
        "land_holding_acres": "Landholding in acres",
    }

    recommended = []

    for field, label in recommended_fields.items():
        if profile.get(field) is None:
            recommended.append(label)

    profile_complete = len(missing) == 0

    trace = state.get("trace", []) + [
        "Intake Agent: validated required profile fields.",
        f"Intake Agent: {len(missing)} required and "
        f"{len(recommended)} recommended information field(s) missing."
    ]

    return {
        "missing_information": missing,
        "recommended_information": recommended,
        "profile_complete": profile_complete,
        "trace": trace
    }

