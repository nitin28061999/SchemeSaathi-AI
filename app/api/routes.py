
import logging
import secrets
from uuid import uuid4
from app.services.audit import log_audit_event
from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.schemas.requests import CitizenProfile, ContinueAssistRequest
from app.schemas.responses import AssistResponse, DocumentDetail
from app.services.case_store import CaseStore

router = APIRouter()
logger = logging.getLogger(__name__)
def run_assistance(*args, **kwargs):
    from app.services.graph import run_assistance as workflow

    return workflow(*args, **kwargs)
# Persistent repository for citizen assistance cases.
case_store = CaseStore(
    db_path=settings.case_db_path,
    encryption_key=settings.case_encryption_key,
)


@router.post(
    "/assist",
    response_model=AssistResponse,
    tags=["Citizen Assistance"],
)
def assist(profile: CitizenProfile):
    if not profile.consent:
        raise HTTPException(
            status_code=400,
            detail="Please provide consent before processing this profile.",
        )

    case_id = str(uuid4())
    continuation_token = secrets.token_urlsafe(32)
    profile_data = profile.model_dump()

    try:
        result = run_assistance(profile_data, case_id)

        # Save the profile and hashed continuation token.
        case_store.create_case(
            case_id=case_id,
            access_token=continuation_token,
            profile=profile_data,
        )
        log_audit_event(
            "case_created",
            case_id=case_id,
        )

    except Exception:  # noqa: BLE001
        logger.error(
            "Assistance workflow failed. Case ID: %s",
            case_id,
        )
        log_audit_event(
            "case_created",
            case_id=case_id,
            outcome="failure",
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to process your request at this time.",
        ) from None

    profile_complete = result.get("profile_complete", False)
    matches = result.get("matches", [])

    if not profile_complete:
        status = "needs_clarification"
        summary = result.get(
            "summary",
            "Please provide the missing information.",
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
        recommended_information=result.get("recommended_information", []),
        potential_matches=matches,
        document_checklist=result.get("document_checklist", []),
        document_details=[
            DocumentDetail.model_validate(detail)
            for detail in result.get("document_details", [])
        ],
        next_steps=result.get("next_steps", []),
        safety_notice=(
            "DEMO ONLY: The included scheme records are synthetic fixtures. "
            "They are not official schemes and must not be used for real "
            "eligibility decisions. Verify all criteria and instructions "
            "with the relevant government department."
        ),
        workflow_trace=result.get("trace", []),
        continuation_token=continuation_token,
    )

@router.post(
    "/assist/{case_id}/continue",
    response_model=AssistResponse,
    tags=["Citizen Assistance"],
)
def continue_assist(
    case_id: str,
    request: ContinueAssistRequest,
):
    # Authenticate the citizen before accessing their profile.
    existing_case = case_store.get_case(
        case_id=case_id,
        access_token=request.access_token,
    )

    if existing_case is None:
        log_audit_event(
            "case_accessed",
            case_id=case_id,
            outcome="failure",
        )
        raise HTTPException(
            status_code=404,
            detail="Case not found or access credentials are invalid.",
        )
    log_audit_event(
        "case_accessed",
        case_id=case_id,
    )

    # Merge only explicitly supplied, non-null values.
    updated_fields = request.updates.model_dump(
        exclude_unset=True,
        exclude_none=True,
    )

    updated_profile = existing_case["profile"].copy()
    updated_profile.update(updated_fields)

    # Preserve the original consent record.
    updated_profile["consent"] = True
    new_continuation_token = secrets.token_urlsafe(32)

    try:
        # Rerun the workflow with the original case ID.
        result = run_assistance(updated_profile, case_id)

        # Persist changes only after successful workflow execution.
        saved = case_store.update_profile_and_rotate_token(
            case_id=case_id,
            current_token=request.access_token,
            new_token=new_continuation_token,
            profile=updated_profile,
        )

        if not saved:
            raise RuntimeError("Case persistence failed.")
        log_audit_event(
            "case_updated",
            case_id=case_id,
        )

        log_audit_event(
            "token_rotated",
            case_id=case_id,
        )
    except Exception:  # noqa: BLE001
        logger.error(
            "Assistance continuation failed. Case ID: %s",
            case_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to continue your request at this time.",
        ) from None

    profile_complete = result.get("profile_complete", False)
    matches = result.get("matches", [])

    if not profile_complete:
        status = "needs_clarification"
        summary = result.get(
            "summary",
            "Please provide the missing information.",
        )
    elif not matches:
        status = "no_matches"
        summary = "No matching records were found in the demo corpus."
    else:
        status = "completed_demo"
        summary = (
            f"Processed your updated profile and found {len(matches)} "
            "matching demo-corpus record(s)."
        )

    return AssistResponse(
        case_id=case_id,
        status=status,
        summary=summary,
        profile_complete=profile_complete,
        missing_information=result.get("missing_information", []),
        recommended_information=result.get("recommended_information", []),
        potential_matches=matches,
        document_checklist=result.get("document_checklist", []),
        document_details=[
            DocumentDetail.model_validate(detail)
            for detail in result.get("document_details", [])
        ],
        next_steps=result.get("next_steps", []),
        safety_notice=(
            "DEMO ONLY: The included scheme records are synthetic fixtures. "
            "They are not official schemes and must not be used for real "
            "eligibility decisions. Verify all criteria and instructions "
            "with the relevant government department."
        ),
        workflow_trace=result.get("trace", []),
        continuation_token=new_continuation_token,
    )
