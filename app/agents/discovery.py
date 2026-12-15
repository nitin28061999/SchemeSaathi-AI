
import json
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.agents.state import SchemeState
from app.core.config import settings

VALID_SOURCE_TYPES = {"synthetic_demo", "official"}
VALID_VERIFICATION_STATUSES = {
    "not_applicable",
    "unverified",
    "verified",
}


def validate_scheme_record(scheme: dict[str, Any]) -> None:
    """Validate scheme structure and source metadata."""

    required_fields = [
        "scheme_id",
        "name",
        "state",
        "occupation",
        "documents",
        "source_type",
        "source_name",
        "source_url",
        "source_checked_on",
        "verification_status",
        "evidence_note",
        "is_demo",
    ]

    missing = [
        field for field in required_fields
        if field not in scheme
    ]

    if missing:
        raise ValueError(
            f"Scheme {scheme.get('scheme_id', 'UNKNOWN')} "
            f"is missing fields: {missing}"
        )

    if not isinstance(scheme["occupation"], list):
        raise TypeError("Scheme occupation must be a list.")

    if not isinstance(scheme["documents"], list):
        raise TypeError("Scheme documents must be a list.")

    source_type = scheme["source_type"]
    verification = scheme["verification_status"]

    if source_type not in VALID_SOURCE_TYPES:
        raise ValueError(f"Invalid source_type: {source_type}")

    if verification not in VALID_VERIFICATION_STATUSES:
        raise ValueError(
            f"Invalid verification_status: {verification}"
        )

    if source_type == "synthetic_demo":
        if scheme["is_demo"] is not True:
            raise ValueError(
                "Synthetic records must have is_demo=true."
            )

        if verification != "not_applicable":
            raise ValueError(
                "Synthetic records must use "
                "verification_status='not_applicable'."
            )

    elif source_type == "official":
        if scheme["is_demo"] is not False:
            raise ValueError(
                "Official records must have is_demo=false."
            )

        if verification == "not_applicable":
            raise ValueError(
                "Official records cannot use "
                "verification_status='not_applicable'."
            )

        if verification == "verified":
            url = scheme.get("source_url", "")
            parsed_url = urlparse(url)

            if parsed_url.scheme != "https" or not parsed_url.netloc:
                raise ValueError(
                    "Verified official records require an HTTPS source URL."
                )

            if not scheme.get("department"):
                raise ValueError(
                    "Verified official records require a department."
                )

            if not scheme.get("evidence_note"):
                raise ValueError(
                    "Verified official records require an evidence note."
                )

            checked_on = scheme.get("source_checked_on", "")

            try:
                date.fromisoformat(checked_on)
            except (TypeError, ValueError):
                raise ValueError(
                    "Verified records require source_checked_on "
                    "in YYYY-MM-DD format."
                )


def load_schemes() -> list[dict[str, Any]]:
    configured_path = Path(settings.scheme_data_path)

    if not configured_path.is_absolute():
        project_root = Path(__file__).resolve().parents[2]
        configured_path = project_root / configured_path

    if not configured_path.is_file():
        raise FileNotFoundError(
            f"Scheme data file not found: {configured_path}"
        )

    data = json.loads(
        configured_path.read_text(encoding="utf-8")
    )

    if not isinstance(data, list):
        raise TypeError("Scheme data must contain a JSON list.")

    for index, scheme in enumerate(data):
        if not isinstance(scheme, dict):
            raise TypeError(
                f"Scheme record at index {index} must be an object."
            )

        try:
            validate_scheme_record(scheme)
        except ValueError as exc:
            raise ValueError(
                f"Invalid scheme record at index {index}: {exc}"
            ) from exc

    return data


def discovery_agent(state: SchemeState) -> SchemeState:
    profile = state.get("profile", {})

    state_name = str(
        profile.get("state") or ""
    ).strip().casefold()

    occupation = str(
        profile.get("occupation") or ""
    ).strip().casefold()

    schemes = load_schemes()
    found = []

    if state_name and occupation:
        for scheme in schemes:
            scheme_state = str(
                scheme.get("state") or ""
            ).strip().casefold()

            occupations = [
                str(item).strip().casefold()
                for item in scheme.get("occupation", [])
            ]

            if (
                scheme_state == state_name
                and occupation in occupations
            ):
                found.append(scheme)

    trace = state.get("trace", []) + [
        f"Discovery Agent: retrieved {len(found)} matching records "  # noqa: ISC004
        "after validating source metadata."
    ]

    return {
        "schemes": found,
        "trace": trace,
    }
