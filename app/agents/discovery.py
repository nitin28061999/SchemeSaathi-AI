
import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.agents.state import SchemeState
from app.core.config import settings
from app.schemas.scheme import SchemeRecord


def validate_scheme_record(scheme: dict[str, Any]) -> None:
    """Validate a scheme record using the central Pydantic model."""
    try:
        SchemeRecord.model_validate(scheme)
    except ValidationError as exc:
        raise ValueError(
            f"Invalid scheme record: {exc}"
        ) from exc

def load_schemes() -> list[dict[str, Any]]:
    """Load and validate all scheme records."""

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

    validated_records = []

    for index, scheme in enumerate(data):
        if not isinstance(scheme, dict):
            raise TypeError(
                f"Scheme record at index {index} must be an object."
            )

        try:
            validated = SchemeRecord.model_validate(scheme)
            validated_records.append(validated.model_dump())
        except ValidationError as exc:
            raise ValueError(
                f"Invalid scheme record at index {index}: {exc}"
            ) from exc

    return validated_records

def is_discoverable_record(scheme: dict[str, Any]) -> bool:
    """Apply the citizen-facing discovery policy.

    Synthetic records are allowed for clearly labelled demos.
    Official records must have a verified status in their metadata.
    This does not independently authenticate the source.
    """

    if scheme.get("source_type") == "synthetic_demo":
        return scheme.get("is_demo") is True

    if scheme.get("source_type") == "official":
        return (
            scheme.get("is_demo") is False
            and scheme.get("verification_status") == "verified"
        )

    return False

def discovery_agent(state: SchemeState) -> SchemeState:
    """Discover matching records that pass the discovery policy."""

    profile = state.get("profile", {})

    state_name = str(
        profile.get("state") or ""
    ).strip().casefold()

    occupation = str(
        profile.get("occupation") or ""
    ).strip().casefold()

    schemes = load_schemes()

    found = []
    excluded_unverified = 0

    if state_name and occupation:
        for scheme in schemes:
            if not is_discoverable_record(scheme):
                if scheme.get("source_type") == "official":
                    excluded_unverified += 1
                continue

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
        f"Discovery Agent: retrieved {len(found)} matching records; "  # noqa: ISC004
        f"excluded {excluded_unverified} unverified or "
        "non-discoverable official records."
    ]

    return {
        "schemes": found,
        "trace": trace,
    }
