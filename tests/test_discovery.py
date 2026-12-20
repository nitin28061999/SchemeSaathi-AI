from datetime import date

import pytest

from app.agents.discovery import (
    discovery_agent,
    is_discoverable_record,
    load_scheme_catalogue,
    load_scheme_sources,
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

    assert len(schemes) == 3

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

def test_official_record_rejects_lookalike_government_domain(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["source_url"] = "https://gov.in.example.com/scheme"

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


def test_discovery_excludes_official_records_without_source_evidence(
    synthetic_scheme,
    monkeypatch,
):
    demo_record = synthetic_scheme
    official_record = make_official_record(synthetic_scheme)

    monkeypatch.setattr(
        "app.agents.discovery.load_schemes",
        lambda: [demo_record, official_record],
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
        for scheme in result.get("schemes", [])
    ]

    assert "TEST-001" in discovered_ids
    assert "OFFICIAL-TEST-001" not in discovered_ids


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


def test_load_schemes_combines_demo_and_official_catalogues():
    schemes = load_schemes()

    assert len(schemes) == 3
    demo_schemes = [
        scheme for scheme in schemes
        if scheme["source_type"] == "synthetic_demo"
    ]
    official_schemes = [
        scheme for scheme in schemes
        if scheme["source_type"] == "official"
    ]

    assert len(demo_schemes) == 2
    assert len(official_schemes) == 1
    official_scheme = official_schemes[0]
    assert official_scheme["scheme_id"] == "RJ-MUSHROOM-001"
    assert official_scheme["verification_status"] == "unverified"
    assert is_discoverable_record(official_scheme) is False
    assert all(
        is_discoverable_record(scheme)
        for scheme in demo_schemes
    )


def test_official_catalogue_rejects_synthetic_record(
    synthetic_scheme,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.agents.discovery.load_json_list",
        lambda path: [synthetic_scheme],
    )

    with pytest.raises(ValueError, match="Expected source_type"):
        load_scheme_catalogue(
            "unused.json",
            "official",
        )


def test_source_referencing_unknown_scheme_is_rejected(monkeypatch):
    source = {
        "source_id": "SRC-UNKNOWN-001",
        "scheme_id": "UNKNOWN-SCHEME",
        "title": "Illustrative guideline",
        "department": "Illustrative Department",
        "source_type": "government_guideline",
        "source_status": "historical",
        "source_url": "https://department.gov.in/guideline.pdf",
        "retrieved_at": "2026-12-19T10:00:00Z",
        "evidence_note": "Test fixture only.",
    }

    monkeypatch.setattr(
        "app.agents.discovery.load_json_list",
        lambda path: [source],
    )

    with pytest.raises(ValueError, match="unknown official scheme"):
        load_scheme_sources(set())


def test_malformed_source_record_is_rejected(monkeypatch):
    monkeypatch.setattr(
        "app.agents.discovery.load_json_list",
        lambda path: [{"source_id": "MISSING-REQUIRED-FIELDS"}],
    )

    with pytest.raises(ValueError, match="Invalid scheme source"):
        load_scheme_sources({"OFFICIAL-TEST-001"})


def make_source_evidence(scheme_id, **overrides):
    today = date.today()
    source = {
        "source_id": "SRC-TEST-001",
        "scheme_id": scheme_id,
        "title": "Illustrative government guideline",
        "department": "Illustrative Department",
        "source_type": "government_guideline",
        "source_status": "current",
        "source_url": "https://department.gov.in/guideline.pdf",
        "retrieved_at": "2026-12-19T10:00:00Z",
        "reviewed_on": today.isoformat(),
        "evidence_note": "Structural test fixture only.",
    }
    source.update(overrides)
    return source


def test_official_record_with_current_linked_evidence_is_discoverable(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["publication_approval"] = {
    "status": "approved",
    "approved_by": "Test Reviewer",
    "approved_on": date.today().isoformat(),
    "approval_reference": "TEST-APPROVAL-001",
    "reconciliation_evidence": (
        "Current source evidence reconciled for testing."
    ),
}
    record["source_evidence"] = [
        make_source_evidence(record["scheme_id"])
    ]

    assert is_discoverable_record(record) is True

def test_conflicting_source_blocks_approved_official_record(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)

    record["publication_approval"] = {
        "status": "approved",
        "approved_by": "Test Reviewer",
        "approved_on": date.today().isoformat(),
        "approval_reference": "TEST-APPROVAL-001",
        "reconciliation_evidence": "Test reconciliation.",
    }

    current_source = make_source_evidence(
        record["scheme_id"]
    )

    conflicting_source = make_source_evidence(
        record["scheme_id"]
    )
    conflicting_source["source_id"] = "TEST-SOURCE-CONFLICT"
    conflicting_source["source_status"] = "conflicting"

    record["source_evidence"] = [
        current_source,
        conflicting_source,
    ]

    assert is_discoverable_record(record) is False

def test_official_record_without_evidence_is_not_discoverable(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["source_evidence"] = []

    assert is_discoverable_record(record) is False


def test_historical_source_evidence_is_not_discoverable(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["source_evidence"] = [
        make_source_evidence(
            record["scheme_id"],
            source_status="historical",
        )
    ]

    assert is_discoverable_record(record) is False


def test_conflicting_source_evidence_is_not_discoverable(
    synthetic_scheme,
):
    record = make_official_record(synthetic_scheme)
    record["source_evidence"] = [
        make_source_evidence(
            record["scheme_id"],
            source_status="conflicting",
        )
    ]

    assert is_discoverable_record(record) is False


def test_load_schemes_attaches_sources_to_matching_official_record(
    synthetic_scheme,
    monkeypatch,
):
    demo = synthetic_scheme.copy()
    official = make_official_record(synthetic_scheme)
    source = make_source_evidence(official["scheme_id"])

    def fake_catalogue(path, expected_source_type):
        if expected_source_type == "synthetic_demo":
            return [demo.copy()]
        return [official.copy()]

    monkeypatch.setattr(
        "app.agents.discovery.load_scheme_catalogue",
        fake_catalogue,
    )

    monkeypatch.setattr(
        "app.agents.discovery.load_scheme_sources",
        lambda official_ids: [source.copy()],
    )

    schemes = load_schemes()
    by_id = {
        scheme["scheme_id"]: scheme
        for scheme in schemes
    }

    assert by_id["OFFICIAL-TEST-001"]["source_evidence"] == [source]
    assert "source_evidence" not in by_id["TEST-001"]


def test_duplicate_source_ids_are_rejected(monkeypatch):
    from app.agents.discovery import load_scheme_sources

    source = make_source_evidence("OFFICIAL-TEST-001")
    monkeypatch.setattr(
        "app.agents.discovery.load_json_list",
        lambda path: [source, source.copy()],
    )

    with pytest.raises(ValueError, match="Duplicate source_id"):
        load_scheme_sources({"OFFICIAL-TEST-001"})
