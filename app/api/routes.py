
import logging
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from app.schemas.requests import CitizenProfile
from app.schemas.responses import AssistResponse
from app.services.graph import run_assistance

router = APIRouter()

logger = logging.getLogger(__name__)


@router.post(
    "/assist",
    response_model=AssistResponse,
    tags=["Citizen Assistance"]
)
def assist(profile: CitizenProfile):
    if not profile.consent:
        raise HTTPException(
            status_code=400,
            detail="Please provide consent before processing this profile."
        )

    case_id = str(uuid4())

    try:
        result = run_assistance(profile.model_dump(), case_id)

    except Exception:  # noqa: BLE001 - boundary handling must not leak workflow failures
        # Do not log citizen profile data, exception messages,
        # credentials, or other potentially sensitive information.
        logger.error(
            "Assistance workflow failed. Case ID: %s",
            case_id
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process your request at this time."
        ) from None

    profile_complete = result.get("profile_complete", False)
    matches = result.get("matches", [])

    if not profile_complete:
        status = "needs_clarification"
        summary = result.get(
            "summary",
            "Please provide the missing information."
        )

    elif not matches:
        status = "no_matches"
        summary = "No matching records were found in the demo corpus."

    else:
        status = "completed_demo"
        summary = (
            f"Processed your profile and found {len(matches)} "
            "matching demo-corpus record(s)."
        )

    return AssistResponse(
        case_id=case_id,
        status=status,
        summary=summary,
        profile_complete=profile_complete,
        missing_information=result.get("missing_information", []),
        recommended_information=result.get(
            "recommended_information", []
        ),
        potential_matches=matches,
        document_checklist=result.get("document_checklist", []),
        document_details=result.get("document_details", []),
        next_steps=result.get("next_steps", []),
        safety_notice=(
            "DEMO ONLY: The included scheme records are synthetic fixtures. "
            "They are not official schemes and must not be used for real "
            "eligibility decisions. Verify all criteria and instructions "
            "with the relevant government department."
        ),
        workflow_trace=result.get("trace", [])
    )
