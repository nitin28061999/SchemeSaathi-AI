import logging

from app.core.request_context import request_id_var


audit_logger = logging.getLogger("scheme_saathi.audit")


ALLOWED_AUDIT_EVENTS = {
    "case_created",
    "case_accessed",
    "case_updated",
    "token_rotated",
    "case_revoked",
}


def log_audit_event(
    event: str,
    *,
    case_id: str,
    outcome: str = "success",
) -> None:
    """Write a privacy-conscious citizen case audit event."""

    if event not in ALLOWED_AUDIT_EVENTS:
        raise ValueError("Unsupported audit event")

    if outcome not in {"success", "failure"}:
        raise ValueError("Unsupported audit outcome")

    audit_logger.info(
        "Citizen case audit event",
        extra={
            "request_id": request_id_var.get(),
            "event": event,
            "case_id": case_id,
            "outcome": outcome,
        },
    )
