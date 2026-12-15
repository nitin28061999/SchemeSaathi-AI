
from typing import TypedDict, Any


class SchemeState(TypedDict, total=False):
    case_id: str
    profile: dict[str, Any]
    consent: bool

    missing_information: list[str]
    recommended_information: list[str]
    profile_complete: bool

    schemes: list[dict[str, Any]]
    matches: list[dict[str, Any]]
    document_checklist: list[str]
    next_steps: list[str]

    summary: str
    trace: list[str]

