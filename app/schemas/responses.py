
from pydantic import BaseModel
from typing import Any


class AssistResponse(BaseModel):
    case_id: str
    status: str
    summary: str
    profile_complete: bool
    missing_information: list[str]
    recommended_information: list[str]
    potential_matches: list[dict[str, Any]]
    document_checklist: list[str]
    next_steps: list[str]
    safety_notice: str
    workflow_trace: list[str]
