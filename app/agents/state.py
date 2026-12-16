
from typing import Any, TypedDict


class SchemeState(TypedDict, total=False):
    # Request context
    case_id: str
    profile: dict[str, Any]
    consent: bool

    # Intake and clarification
    missing_information: list[str]
    recommended_information: list[str]
    profile_complete: bool

    # Scheme discovery
    schemes: list[dict[str, Any]]
    matches: list[dict[str, Any]]

    # Eligibility and documents
    document_checklist: list[str]
    document_details: list[dict[str, Any]]

    # Citizen assistance
    next_steps: list[str]
    summary: str

    # Workflow observability
    trace: list[str]
