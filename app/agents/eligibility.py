from pydantic import ValidationError

from app.agents.state import SchemeState
from app.schemas.scheme import SchemeRecord
from app.schemas.scheme_source import SchemeSource
from app.services.verification import evaluate_scheme_publication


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

    rule = {
        "minimum": minimum,
        "maximum": maximum,
    }

    if profile_value is None:
        return {
            "criterion": criterion,
            "result": None,
            "profile_value": None,
            "rule": rule,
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
        "rule": rule,
        "unit": unit,
    }


def get_record_label(scheme: dict) -> str:
    """Describe the record's provenance without overstating verification."""

    if scheme.get("source_type") == "synthetic_demo":
        return "Synthetic demo record — not a real government scheme."

    if scheme.get("verification_status") == "verified":
        return (
            "Official record with verification metadata recorded. "
            "Confirm the source and current scheme rules."
        )

    return (
        "Official-source record marked unverified. "
        "Do not rely on it for an eligibility decision."
    )

def build_publication_transparency(
    decision,
    sources: list[SchemeSource],
) -> dict:
    """Build a citizen-safe publication transparency summary."""

    status = decision.status

    explanations = {
        "approved": (
            "This scheme has passed the current publication "
            "verification checks. Confirm the latest conditions "
            "with the department before applying."
        ),
        "pending": (
            "This scheme is still being reviewed. Its benefits "
            "and eligibility conditions are not confirmed."
        ),
        "blocked": (
            "This scheme cannot currently be recommended because "
            "conflicting or blocking evidence requires resolution."
        ),
    }

    public_sources = [
        {
            "title": source.title,
            "department": source.department,
            "url": source.source_url,
            "status": source.source_status,
            "reviewed_on": (
                source.reviewed_on.isoformat()
                if source.reviewed_on else None
            ),
            "effective_from": (
                source.effective_from.isoformat()
                if source.effective_from else None
            ),
            "effective_to": (
                source.effective_to.isoformat()
                if source.effective_to else None
            ),
        }
        for source in sources
    ]

    conflicts = [
        {
            "title": source.title,
            "department": source.department,
            "url": source.source_url,
        }
        for source in sources
        if source.source_status == "conflicting"
    ]

    return {
        "status": status,
        "explanation": explanations[status],
        "sources": public_sources,
        "conflicts": conflicts,
    }
def eligibility_agent(state: SchemeState) -> SchemeState:
    # sourcery skip: low-code-quality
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
        if scheme.get("source_type") == "official":
            evidence = scheme.get("source_evidence", [])

            try:
                if not isinstance(evidence, list):
                    raise TypeError("Invalid source evidence collection.")

                scheme_fields = {
                    key: value
                    for key, value in scheme.items()
                    if key != "source_evidence"
                }

                validated_scheme = SchemeRecord.model_validate(
                    scheme_fields
                )

                validated_sources = [
                    SchemeSource.model_validate(source)
                    for source in evidence
                    if isinstance(source, dict)
                ]

                if len(validated_sources) != len(evidence):
                    raise ValueError("Malformed source evidence.")

                decision = evaluate_scheme_publication(
                    validated_scheme,
                    validated_sources,
                )

            except (ValidationError, ValueError, TypeError):
                decision = None

            if decision is None or decision.status != "approved":
                status = (
                    decision.status
                    if decision is not None
                    else "pending"
                )

                matches.append({
                    "scheme_id": scheme.get("scheme_id", ""),
                    "scheme_name": scheme.get("name", ""),
                    "assessment": (
                        "publication_blocked"
                        if status == "blocked"
                        else "publication_pending"
                    ),
                    "explanation": (
                        "Eligibility assessment withheld because "
                        "official publication requirements have not "
                        "been satisfied."
                    ),
                    "checks": [],
                    "failed_criteria": [],
                    "unknown_criteria": [],
                    "record_label": (
                        "Official scheme not cleared for publication."
                    ),
                    "publication_status": status,
                    "publication_reasons": (
                        decision.reasons
                        if decision is not None
                        else ["Scheme or source evidence failed validation."]
                    ),
                    "publication_transparency": (
                        build_publication_transparency(
                            decision,
                            validated_sources,
                        )
                        if decision is not None
                        else {
                            "status": "pending",
                            "explanation": (
                                "Scheme or source evidence could not "
                                "be validated. This scheme is not "
                                "cleared for publication."
                            ),
                            "sources": [],
                            "conflicts": [],
                        }
                    ),
                    "source": {
                        "name": scheme.get("source_name", ""),
                        "url": scheme.get("source_url", ""),
                        "source_type": "official",
                        "verification_status": scheme.get(
                            "verification_status", "unverified"
                        ),
                        "is_demo": False,
                    },
                    "disclaimer": (
                        "No eligibility assessment was performed because "
                        "the official scheme has not passed publication "
                        "verification."
                    ),
                })
                continue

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
                "More information is required to assess all "
                "configured criteria."
            )
        else:
            assessment = "potentially_eligible"
            explanation = (
                "All configured criteria passed. This is not an "
                "official eligibility confirmation."
            )

        source_type = scheme.get("source_type", "unknown")
        verification_status = scheme.get(
            "verification_status", "unverified"
        )

        matches.append({
            "scheme_id": scheme["scheme_id"],
            "scheme_name": scheme["name"],
            "assessment": assessment,
            "explanation": explanation,
            "checks": checks,
            "failed_criteria": failed,
            "unknown_criteria": unknown,
            "record_label": get_record_label(scheme),
            "publication_transparency": (
                build_publication_transparency(
                    decision,
                    validated_sources,
                )
                if source_type == "official"
                else None
            ),
            "source": {
                "name": scheme.get(
                    "source_name", "Source not provided"
                ),
                "url": scheme.get("source_url", ""),
                "checked_on": scheme.get("source_checked_on", ""),
                "source_type": source_type,
                "verification_status": verification_status,
                "verification_method": scheme.get(
                    "verification_method", "not_verified"
                ),
                "verification_evidence": scheme.get(
                    "verification_evidence"
                ),
                "is_demo": scheme.get("is_demo", False),
            },
            "disclaimer": (
                "This is a preliminary rule-based assessment based "
                "on the record currently available. It is not an "
                "official eligibility decision. Confirm scheme "
                "existence, current rules and documents with the "
                "relevant government department."
            ),
        })

    trace = state.get("trace", []) + [
        "Eligibility Agent: evaluated configured numeric criteria "  # noqa: ISC004
        "without assuming missing information, and attached record "
        "provenance and verification metadata."
    ]

    return {
        "matches": matches,
        "trace": trace,
    }
