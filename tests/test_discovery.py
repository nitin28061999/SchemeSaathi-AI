
import pytest

from app.agents.discovery import (
    discovery_agent,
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
        "verification_method": "not_verified",
        "verification_evidence": None,
        "department": None,
        "evidence_note": "Artificial test record",
        "is_demo": True,
    }


def make_official_record(synthetic_scheme):
    record = synthetic_scheme.copy()
    record.update({
        "scheme_id": "OFFICIAL-TEST-001",
        "name": "Illustrative Official Record",
        "source_type": "official",
        "is_demo": False,
        "verification_status": "verified",
        "verification_method": "manual_review",
        "verification_evidence": (
            "Test fixture only; no real source was reviewed."
        ),
        "source_name": "Illustrative Department",
        "source_url": "https://department.gov.in/scheme",
        "source_checked_on": "2026-12-15",
        "department": "Illustrative Department",
        "evidence_note": "Structural validation test only.",
    })
    return record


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


def test_synthetic_record_cannot_claim_verification_evidence(
    synthetic_scheme,
):
    synthetic_scheme["verification_evidence"] = "Some evidence"

    with pytest.raises(ValueError):
        validate_scheme_record(synthetic_scheme)


def test_official_record_requires_trusted_https_domain(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["source_url"] = "https://example.com/scheme"

    with pytest.raises(ValueError):
        validate_scheme_record(record)


def test_official_record_requires_verification_evidence(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["verification_evidence"] = None

    with pytest.raises(ValueError):
        validate_scheme_record(record)


def test_official_record_with_structural_metadata_is_accepted(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)

    validate_scheme_record(record)


def test_invalid_source_type_is_rejected(synthetic_scheme):
    synthetic_scheme["source_type"] = "unknown"

    with pytest.raises(ValueError):
        validate_scheme_record(synthetic_scheme)


def test_discovery_excludes_unverified_official_records(
    synthetic_scheme,
    monkeypatch,
):
    demo_record = synthetic_scheme
    unverified_record = make_official_record(synthetic_scheme)
    unverified_record.update({
        "verification_status": "unverified",
        "verification_method": "not_verified",
        "verification_evidence": None,
    })
    verified_record = make_official_record(synthetic_scheme)

    monkeypatch.setattr(
        "app.agents.discovery.load_schemes",
        lambda: [
            demo_record,
            unverified_record,
            verified_record,
        ],
    )

    result = discovery_agent({
        "profile": {
            "state": "Rajasthan",
            "occupation": "farmer",
        },
        "trace": [],
    })

    discovered_ids = [
        scheme["scheme_id"]
        for scheme in result["schemes"] # pyright: ignore[reportTypedDictNotRequiredAccess]
    ]
    assert "TEST-001" in discovered_ids
    assert "OFFICIAL-TEST-001" in discovered_ids
    assert len(discovered_ids) == 2
    assert any(
        "excluded 1" in item
        for item in result["trace"] # pyright: ignore[reportTypedDictNotRequiredAccess]
    )


def test_discovery_excludes_unknown_record_types(
    synthetic_scheme,
    monkeypatch,
):
    unknown_record = synthetic_scheme.copy()
    unknown_record["source_type"] = "unknown"
    monkeypatch.setattr(
        "app.agents.discovery.load_schemes",
        lambda: [unknown_record],
    )

    result = discovery_agent({
        "profile": {
            "state": "Rajasthan",
            "occupation": "farmer",
        },
        "trace": [],
    })

    assert result["schemes"] == [] # pyright: ignore[reportTypedDictNotRequiredAccess]
