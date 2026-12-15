
from app.agents.state import SchemeState


def evaluate_range(
    criterion: str,
    profile_value,
    minimum=None,
    maximum=None,
    unit: str = "",
):
    """Evaluate a minimum, maximum, or bounded numeric criterion."""

    if minimum is None and maximum is None:
        return None

    if profile_value is None:
        return {
            "criterion": criterion,
            "result": None,
            "profile_value": None,
            "rule": {
                "minimum": minimum,
                "maximum": maximum,
            },
            "unit": unit,
        }

    passed = True

    if minimum is not None and profile_value < minimum:
        passed = False

    if maximum is not None and profile_value > maximum:
        passed = False

    return {
        "criterion": criterion,
        "result": passed,
        "profile_value": profile_value,
        "rule": {
            "minimum": minimum,
            "maximum": maximum,
        },
        "unit": unit,
    }


def eligibility_agent(state: SchemeState) -> SchemeState:
    profile = state.get("profile", {})
    matches = []

    criteria = [
        {
            "name": "Age",
            "profile_key": "age",
            "minimum_key": "age_min",
            "maximum_key": "age_max",
            "unit": "years",
        },
        {
            "name": "Annual income",
            "profile_key": "annual_income_inr",
            "minimum_key": "income_min_inr",
            "maximum_key": "income_max_inr",
            "unit": "INR",
        },
        {
            "name": "Landholding",
            "profile_key": "land_holding_acres",
            "minimum_key": "land_min_acres",
            "maximum_key": "land_max_acres",
            "unit": "acres",
        },
    ]

    for scheme in state.get("schemes", []):
        checks = []
        unknown = []

        for criterion in criteria:
            result = evaluate_range(
                criterion=criterion["name"],
                profile_value=profile.get(criterion["profile_key"]),
                minimum=scheme.get(criterion["minimum_key"]),
                maximum=scheme.get(criterion["maximum_key"]),
                unit=criterion["unit"],
            )

            # Ignore criteria that the scheme does not define.
            if result is None:
                continue

            if result["result"] is None:
                unknown.append(criterion["name"])
            else:
                checks.append(result)

        failed = [
            check["criterion"]
            for check in checks
            if check["result"] is False
        ]

        if failed:
            assessment = "criteria_not_met"
            explanation = (
                "One or more configured criteria were not satisfied."
            )
        elif unknown:
            assessment = "insufficient_information"
            explanation = (
                "More information is required to assess all configured criteria."
            )
        else:
            assessment = "potentially_eligible"
            explanation = (
                "All configured criteria passed. This is not an official "
                "eligibility confirmation."
            )

        matches.append({
            "scheme_id": scheme["scheme_id"],
            "scheme_name": scheme["name"],
            "assessment": assessment,
            "explanation": explanation,
            "checks": checks,
            "failed_criteria": failed,
            "unknown_criteria": unknown,
            "source": {
                "name": scheme.get(
                    "source_name", "Source not provided"
                ),
                "url": scheme.get("source_url", ""),
                "checked_on": scheme.get("source_checked_on", ""),
                "is_demo": scheme.get("is_demo", True),
            },
            "disclaimer": (
                "This is a preliminary rule-based assessment, "
                "not an official eligibility decision. Verify all "
                "criteria against the relevant official source."
            ),
        })

    trace = state.get("trace", []) + [
        "Eligibility Agent: evaluated configured numeric criteria; "  # noqa: ISC004
        "missing information was not assumed."
    ]

    return {
        "matches": matches,
        "trace": trace,
    }
