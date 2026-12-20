import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.agents.state import SchemeState
from app.core.config import settings
from app.schemas.scheme import (
    SchemeRecord,
    is_trusted_government_url,
)
from app.schemas.scheme_source import SchemeSource
from app.services.verification import evaluate_scheme_publication

def resolve_data_path(configured_path: str) -> Path:
    """Resolve a configured data path relative to the project root."""
    path = Path(configured_path)

    if not path.is_absolute():
        project_root = Path(__file__).resolve().parents[2]
        path = project_root / path

    return path


def load_json_list(configured_path: str) -> list[dict[str, Any]]:
    """Load a JSON file containing a list of objects."""
    path = resolve_data_path(configured_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Scheme data file not found: {path}"
        )

    data = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(data, list):
        raise TypeError("Scheme data must contain a JSON list.")

    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise TypeError(
                f"Record at index {index} must be an object."
            )

    return data


def validate_scheme_record(scheme: dict[str, Any]) -> None:
    """Validate scheme fields; source evidence has its own schema."""
    try:
        scheme_fields = {
            key: value
            for key, value in scheme.items()
            if key != "source_evidence"
        }
        SchemeRecord.model_validate(scheme_fields)
    except ValidationError as exc:
        raise ValueError(
            f"Invalid scheme record: {exc}"
        ) from exc


def load_scheme_catalogue(
    configured_path: str,
    expected_source_type: str,
) -> list[dict[str, Any]]:
    """Load and validate one type of scheme catalogue."""
    data = load_json_list(configured_path)
    validated_records = []

    for index, scheme in enumerate(data):
        try:
            validated = SchemeRecord.model_validate(scheme)

            if validated.source_type != expected_source_type:
                raise ValueError(
                    f"Expected source_type='{expected_source_type}'."
                )

            validated_records.append(validated.model_dump())

        except (ValidationError, ValueError) as exc:
            raise ValueError(
                f"Invalid scheme record at index {index}: {exc}"
            ) from exc

    return validated_records


def load_scheme_sources(
    official_scheme_ids: set[str],
) -> list[dict[str, Any]]:
    """Load source evidence and validate scheme references."""
    data = load_json_list(settings.scheme_source_data_path)
    validated_sources = []
    seen_source_ids: set[str] = set()

    for index, source in enumerate(data):
        try:
            validated = SchemeSource.model_validate(source)

            if validated.source_id in seen_source_ids:
                raise ValueError(
                    f"Duplicate source_id: {validated.source_id}"
                )

            if validated.scheme_id not in official_scheme_ids:
                raise ValueError(
                    f"Source references unknown official scheme: "
                    f"{validated.scheme_id}"
                )

            seen_source_ids.add(validated.source_id)
            validated_sources.append(validated.model_dump(mode="json"))

        except (ValidationError, ValueError) as exc:
            raise ValueError(
                f"Invalid scheme source at index {index}: {exc}"
            ) from exc

    return validated_sources


def load_schemes() -> list[dict[str, Any]]:
    """Load catalogues and attach validated source evidence."""
    demo_records = load_scheme_catalogue(
        settings.scheme_data_path,
        "synthetic_demo",
    )

    official_records = load_scheme_catalogue(
        settings.official_scheme_data_path,
        "official",
    )

    official_ids = {
        scheme["scheme_id"]
        for scheme in official_records
    }

    sources = load_scheme_sources(official_ids)

    sources_by_scheme: dict[str, list[dict[str, Any]]] = {}

    for source in sources:
        scheme_id = source["scheme_id"]
        sources_by_scheme.setdefault(scheme_id, []).append(source)

    for scheme in official_records:
        scheme["source_evidence"] = sources_by_scheme.get(
            scheme["scheme_id"],
            [],
        )

    return demo_records + official_records


def is_acceptable_source_evidence(
    source: dict[str, Any],
) -> bool:
    """Check whether source evidence passes the discovery review gate."""
    if source.get("source_status") != "current":
        return False

    source_url = str(source.get("source_url") or "")

    if not is_trusted_government_url(source_url):
        return False

    try:
        reviewed_on = date.fromisoformat(source["reviewed_on"])
    except (KeyError, TypeError, ValueError):
        return False

    today = date.today()

    if reviewed_on > today:
        return False

    if today - reviewed_on > timedelta(days=365):
        return False

    try:
        effective_from = (
            date.fromisoformat(source["effective_from"])
            if source.get("effective_from")
            else None
        )
        effective_to = (
            date.fromisoformat(source["effective_to"])
            if source.get("effective_to")
            else None
        )
    except (TypeError, ValueError):
        return False

    if effective_from and effective_from > today:
        return False

    return not (effective_to and effective_to < today)



def is_discoverable_record(scheme: dict[str, Any]) -> bool:
    """Apply the shared citizen-facing publication policy."""
    if scheme.get("source_type") == "synthetic_demo":
        return scheme.get("is_demo") is True

    if scheme.get("source_type") != "official":
        return False

    evidence = scheme.get("source_evidence", [])

    if not isinstance(evidence, list):
        return False

    try:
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

        # Reject malformed evidence rather than silently ignoring it.
        if len(validated_sources) != len(evidence):
            return False

        decision = evaluate_scheme_publication(
            validated_scheme,
            validated_sources,
        )

        return decision.status == "approved"

    except (ValidationError, ValueError, TypeError):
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
    (
        f"Discovery Agent: retrieved {len(found)} matching records; "
        f"excluded {excluded_unverified} unverified or "
        "non-discoverable official records."
    )
]

    return {
        "schemes": found,
        "trace": trace,
    }
