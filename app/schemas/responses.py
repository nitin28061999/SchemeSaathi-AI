
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class DocumentDetail(BaseModel):
    """Document information with explicit verification provenance."""

    model_config = ConfigDict(extra="forbid")

    name: str
    requirement_status: Literal[
        "required",
        "optional",
        "conditional",
        "unverified",
    ] = "unverified"
    condition: str | None = None
    source_url: str | None = None
    evidence_note: str


class AssistResponse(BaseModel):
    case_id: str
    status: str
    summary: str
    profile_complete: bool
    missing_information: list[str]
    recommended_information: list[str]
    potential_matches: list[dict[str, Any]]
    document_checklist: list[str]
    document_details: list[DocumentDetail]
    next_steps: list[str]
    safety_notice: str
    workflow_trace: list[str]
    continuation_token: str | None = None
