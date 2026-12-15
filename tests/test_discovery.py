
import pytest

from app.agents.discovery import (
    load_schemes,
    validate_scheme_record,
)


@pytest.fixture
def synthetic_scheme():
    return {
        "scheme_id": "TEST-001",
        "name": "Test Scheme",
        "state": "Rajasthan",
        "occupation": ["farmer"],
        "documents": [],
        "source_type": "synthetic_demo",
        "source_name": "Synthetic test",
        "source_url": "",
        "source_checked_on": "not applicable",
        "verification_status": "not_applicable",
        "department": None,
        "evidence_note": "Artificial test record",
        "is_demo": True,
    }


def test_load_schemes_returns_valid_records():
    schemes = load_schemes()

    assert len(schemes) == 2

    for scheme in schemes:
        validate_scheme_record(scheme)


def test_valid_synthetic_record_is_accepted(synthetic_scheme):
    validate_scheme_record(synthetic_scheme)


def test_synthetic_record_cannot_be_marked_verified(
    synthetic_scheme,
):
    synthetic_scheme["verification_status"] = "verified"

    with pytest.raises(ValueError):
        validate_scheme_record(synthetic_scheme)


def test_official_record_requires_https_url_and_department(
    synthetic_scheme,
):
    synthetic_scheme.update({
        "source_type": "official",
        "is_demo": False,
        "verification_status": "verified",
        "source_url": "",
        "department": None,
        "source_checked_on": "2026-12-15",
    })

    with pytest.raises(ValueError):
        validate_scheme_record(synthetic_scheme)


def test_official_record_with_complete_metadata_is_accepted(
    synthetic_scheme,
):
    synthetic_scheme.update({
        "source_type": "official",
        "is_demo": False,
        "verification_status": "verified",
        "source_name": "Example Government Department",
        "source_url": "https://example.gov.in/scheme",
        "source_checked_on": "2026-12-15",
        "department": "Example Department",
        "evidence_note": "Test metadata only.",
    })

    validate_scheme_record(synthetic_scheme)


def test_invalid_source_type_is_rejected(synthetic_scheme):
    synthetic_scheme["source_type"] = "unknown"

    with pytest.raises(ValueError):
        validate_scheme_record(synthetic_scheme)
