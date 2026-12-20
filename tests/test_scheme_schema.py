
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas.scheme import SchemeRecord


DATA_PATH = (
    Path(__file__).resolve().parents[1]
    / "app"
    / "data"
    / "demo_schemes.json"
)


@pytest.fixture
def synthetic_scheme():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return data[0]


def make_official_record(synthetic_scheme):
    record = synthetic_scheme.copy()
    record.update({
        "scheme_id": "OFFICIAL-TEST-001",
        "name": "Illustrative Official Record",
        "source_type": "official",
        "source_name": "Illustrative Department",
        "source_url": "https://department.gov.in/scheme",
        "source_checked_on": "2026-12-15",
        "verification_status": "verified",
        "verification_method": "manual_review",
        "verification_evidence": (
            "Test fixture only; no real source was reviewed."
        ),
        "department": "Illustrative Department",
        "evidence_note": "Structural validation test only.",
        "is_demo": False,
    })
    return record


def test_valid_synthetic_scheme_is_accepted(synthetic_scheme):
    scheme = SchemeRecord.model_validate(synthetic_scheme)

    assert scheme.scheme_id == "DEMO-FARM-001"
    assert scheme.source_type == "synthetic_demo"
    assert scheme.is_demo is True
    assert scheme.verification_method == "not_verified"
    assert scheme.verification_evidence is None


def test_invalid_age_range_is_rejected(synthetic_scheme):
    synthetic_scheme["age_min"] = 65
    synthetic_scheme["age_max"] = 18

    with pytest.raises(ValidationError):
        SchemeRecord.model_validate(synthetic_scheme)


def test_synthetic_scheme_cannot_be_marked_verified(synthetic_scheme):
    synthetic_scheme["verification_status"] = "verified"

    with pytest.raises(ValidationError):
        SchemeRecord.model_validate(synthetic_scheme)


def test_synthetic_scheme_cannot_claim_verification_evidence(
    synthetic_scheme,
):
    synthetic_scheme["verification_evidence"] = "Some evidence"

    with pytest.raises(ValidationError):
        SchemeRecord.model_validate(synthetic_scheme)


def test_synthetic_scheme_cannot_have_publication_approval(
    synthetic_scheme,
):
    synthetic_scheme["publication_approval"] = {"status": "pending"}

    with pytest.raises(
        ValidationError,
        match="Synthetic records cannot have publication approval.",
    ):
        SchemeRecord.model_validate(synthetic_scheme)


def test_verified_official_record_requires_valid_metadata(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["source_url"] = "http://department.gov.in/scheme"

    with pytest.raises(ValidationError):
        SchemeRecord.model_validate(record)


def test_verified_official_record_requires_verification_method(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["verification_method"] = "not_verified"

    with pytest.raises(ValidationError):
        SchemeRecord.model_validate(record)


def test_verified_official_record_requires_evidence(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["verification_evidence"] = None

    with pytest.raises(ValidationError):
        SchemeRecord.model_validate(record)


def test_verified_official_record_rejects_untrusted_domain(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["source_url"] = "https://example.com/scheme"

    with pytest.raises(ValidationError):
        SchemeRecord.model_validate(record)


def test_valid_official_record_passes_structural_validation(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)

    scheme = SchemeRecord.model_validate(record)

    assert scheme.source_type == "official"
    assert scheme.verification_status == "verified"
    assert scheme.verification_method == "manual_review"
    assert scheme.is_demo is False

    # This test does NOT establish that the domain or scheme is genuine.


def test_official_record_without_publication_approval_is_accepted(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)

    scheme = SchemeRecord.model_validate(record)

    assert scheme.publication_approval is None


def test_approved_publication_requires_verified_official_metadata(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["verification_status"] = "unverified"
    record["verification_method"] = "not_verified"
    record["verification_evidence"] = None
    record["department"] = None
    record["publication_approval"] = {
        "status": "approved",
        "approved_by": "Reviewer",
        "approved_on": "2026-12-15",
        "approval_reference": "APPROVAL-001",
        "reconciliation_evidence": "Reconciled against source.",
    }

    with pytest.raises(
        ValidationError,
        match="Publication approval requires verified scheme metadata.",
    ):
        SchemeRecord.model_validate(record)


def test_unexpected_fields_are_rejected(synthetic_scheme):
    synthetic_scheme["unknown_field"] = "unexpected"

    with pytest.raises(ValidationError):
        SchemeRecord.model_validate(synthetic_scheme)
