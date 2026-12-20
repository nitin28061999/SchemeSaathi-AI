from typing import Any

from pydantic import ValidationError

from app.agents.state import SchemeState
from app.schemas.scheme import SchemeRecord
from app.schemas.scheme_source import SchemeSource
from app.services.verification import evaluate_scheme_publication


def extract_document_details(document: Any) -> dict[str, Any] | None:
    """Normalize legacy strings and structured document records."""

    if isinstance(document, str):
        name = document.strip()
        if not name:
            return None

        return {
            "name": name,
            "requirement_status": "unverified",
            "condition": None,
            "source_url": None,
            "evidence_note": (
                "Legacy document entry. Requirement has not been "
                "independently verified."
            ),
        }

    if isinstance(document, dict):
        name = str(document.get("name") or "").strip()
        if not name:
            return None

        return {
            "name": name,
            "requirement_status": document.get(
                "requirement_status", "unverified"
            ),
            "condition": document.get("condition"),
            "source_url": document.get("source_url"),
            "evidence_note": document.get(
                "evidence_note",
                "Document requirement has not been independently verified.",
            ),
        }

    return None


def extract_document_name(document: Any) -> str | None:
    """Backward-compatible helper returning only the document name."""

    details = extract_document_details(document)
    return None if details is None else details["name"]


def document_agent(state: SchemeState) -> SchemeState:
    """Prepare a preliminary, provenance-aware document checklist."""

    schemes = state.get("schemes", [])
    matches = state.get("matches", [])

    eligible_ids = {
        match["scheme_id"]
        for match in matches
        if match.get("assessment") in {
            "potentially_eligible",
            "insufficient_information",
        }
    }

    document_details: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    for scheme in schemes:
        if scheme.get("scheme_id") not in eligible_ids:
            continue

        if scheme.get("source_type") == "official":
            evidence = scheme.get("source_evidence", [])

            try:
                if not isinstance(evidence, list):
                    raise ValueError("Invalid source evidence collection.")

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

                if decision.status != "approved":
                    continue

            except (ValidationError, ValueError, TypeError):
                continue

        for document in scheme.get("documents", []):
            details = extract_document_details(document)

            if not details:
                continue

            deduplication_key = details["name"].casefold()

            if deduplication_key in seen_names:
                continue

            seen_names.add(deduplication_key)
            document_details.append(details)

    document_checklist = [item["name"] for item in document_details]

    trace = state.get("trace", []) + [
        "Document Agent: prepared a preliminary document checklist "  # noqa: ISC004
        "with verification metadata. Requirements must be confirmed "
        "against official sources."
    ]

    return {
        "document_checklist": document_checklist,
        "document_details": document_details,  # pyright: ignore[reportReturnType]
        "trace": trace,
    }
