
from datetime import UTC, date, datetime

from app.agents.eligibility import eligibility_agent


def make_official_scheme(approval_status=None):
    today = date.today()

    approval = None

    if approval_status is not None:
        approval = {"status": approval_status}

        if approval_status == "approved":
            approval.update({
                "approved_by": "Test Reviewer",
                "approved_on": today.isoformat(),
                "approval_reference": "TEST-APPROVAL-001",
                "reconciliation_evidence": "Test reconciliation.",
            })

    return {
        "scheme_id": "OFFICIAL-ELIGIBILITY-001",
        "name": "Illustrative Official Scheme",
        "state": "Rajasthan",
        "occupation": ["farmer"],
        "age_min": 18,
        "age_max": 60,
        "source_type": "official",
        "source_name": "Illustrative Department",
        "source_url": "https://department.gov.in/scheme",
        "source_checked_on": today.isoformat(),
        "verification_status": "verified",
        "verification_method": "manual_review",
        "verification_evidence": "Test verification evidence.",
        "department": "Illustrative Department",
        "evidence_note": "Test record.",
        "is_demo": False,
        "publication_approval": approval,
        "source_evidence": [{
            "source_id": "TEST-SOURCE-001",
            "scheme_id": "OFFICIAL-ELIGIBILITY-001",
            "title": "Illustrative Government Guideline",
            "department": "Illustrative Department",
            "source_type": "government_guideline",
            "source_status": "current",
            "source_url": "https://department.gov.in/guideline",
            "retrieved_at": datetime.now(UTC).isoformat(),
            "reviewed_on": today.isoformat(),
            "evidence_note": "Test evidence.",
        }],
    }


def make_demo_scheme():
    return {
        "scheme_id": "DEMO-001",
        "name": "Synthetic Test Scheme",
        "age_min": 18,
        "age_max": 60,
        "source_type": "synthetic_demo",
        "source_name": "Synthetic test",
        "verification_status": "not_applicable",
        "verification_method": "not_verified",
        "is_demo": True,
    }


def run_eligibility(scheme):
    result = eligibility_agent({
        "profile": {"age": 30},
        "schemes": [scheme],
        "trace": [],
    })
    return result.get("matches", [])[0]


def test_unapproved_official_scheme_is_not_assessed():
    result = run_eligibility(
        make_official_scheme(approval_status=None)
    )

    assert result["assessment"] == "publication_pending"
    assert result["publication_status"] == "pending"
    assert result["checks"] == []


def test_blocked_official_scheme_is_not_assessed():
    result = run_eligibility(
        make_official_scheme(approval_status="blocked")
    )

    assert result["assessment"] == "publication_blocked"
    assert result["publication_status"] == "blocked"
    assert result["checks"] == []


def test_conflicting_source_blocks_eligibility():
    scheme = make_official_scheme(approval_status="approved")

    conflicting_source = scheme["source_evidence"][0].copy()
    conflicting_source["source_id"] = "TEST-SOURCE-002"
    conflicting_source["source_status"] = "conflicting"

    scheme["source_evidence"].append(conflicting_source)

    result = run_eligibility(scheme)

    assert result["assessment"] == "publication_blocked"
    assert result["checks"] == []


def test_approved_official_scheme_reaches_normal_assessment():
    result = run_eligibility(
        make_official_scheme(approval_status="approved")
    )

    assert result["assessment"] == "potentially_eligible"
    assert len(result["checks"]) == 1


def test_synthetic_demo_keeps_existing_assessment_behavior():
    result = run_eligibility(make_demo_scheme())

    assert result["assessment"] == "potentially_eligible"
    assert "publication_status" not in result
def test_approved_scheme_includes_public_source_transparency():
    result = run_eligibility(
        make_official_scheme(approval_status="approved")
    )

    transparency = result["publication_transparency"]

    assert transparency["status"] == "approved"
    assert transparency["sources"][0]["title"] == (
        "Illustrative Government Guideline"
    )
    assert transparency["sources"][0]["department"] == (
        "Illustrative Department"
    )
    assert transparency["sources"][0]["status"] == "current"
    assert transparency["conflicts"] == []

    assert "approved_by" not in transparency
    assert "approval_reference" not in transparency


def test_pending_scheme_includes_transparency_explanation():
    result = run_eligibility(
        make_official_scheme(approval_status=None)
    )

    transparency = result["publication_transparency"]

    assert transparency["status"] == "pending"
    assert transparency["explanation"]
    assert transparency["sources"][0]["title"] == (
        "Illustrative Government Guideline"
    )
    assert result["checks"] == []


def test_conflicting_scheme_exposes_conflict_without_approval_details():
    scheme = make_official_scheme(approval_status="approved")

    conflicting_source = scheme["source_evidence"][0].copy()
    conflicting_source["source_id"] = "TEST-SOURCE-002"
    conflicting_source["title"] = "Conflicting Government Notice"
    conflicting_source["source_status"] = "conflicting"

    scheme["source_evidence"].append(conflicting_source)

    result = run_eligibility(scheme)
    transparency = result["publication_transparency"]

    assert transparency["status"] == "blocked"
    assert len(transparency["conflicts"]) == 1
    assert transparency["conflicts"][0]["title"] == (
        "Conflicting Government Notice"
    )
    assert result["checks"] == []
def test_pending_transparency_exposes_source_freshness_and_safe_fields():
    result = run_eligibility(
        make_official_scheme(approval_status=None)
    )

    transparency = result["publication_transparency"]
    source = transparency["sources"][0]

    assert source["url"] == (
        "https://department.gov.in/guideline"
    )
    assert source["reviewed_on"] == date.today().isoformat()
    assert source["effective_from"] is None
    assert source["effective_to"] is None

    assert "approved_by" not in transparency
    assert "approval_reference" not in transparency
    assert "reconciliation_evidence" not in transparency
