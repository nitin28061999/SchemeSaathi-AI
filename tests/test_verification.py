
from datetime import UTC, date, datetime, timedelta

from app.agents.eligibility import eligibility_agent
from app.schemas.scheme import SchemeRecord
from app.schemas.scheme_source import SchemeSource
from app.services.verification import evaluate_scheme_publication


def make_scheme(approval_status: str | None = "approved"):
    today = date.today()

    approval: dict[str, str | date] | None = None

    if approval_status is not None:
        approval = {
            "status": approval_status,
        }

        if approval_status == "approved":
            approval.update({
                "approved_by": "Test Reviewer",
                "approved_on": today,
                "approval_reference": "TEST-APPROVAL-001",
                "reconciliation_evidence": (
                    "Illustrative reconciliation evidence."
                ),
            })

    return SchemeRecord.model_validate({
        "scheme_id": "OFFICIAL-TEST-001",
        "name": "Illustrative Official Scheme",
        "state": "Rajasthan",
        "occupation": ["farmer"],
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
    })


def make_source(
    source_status="current",
    scheme_id="OFFICIAL-TEST-001",
    source_url="https://department.gov.in/guideline",
    reviewed_on=None,
):
    today = date.today()

    return SchemeSource.model_validate({
        "source_id": "TEST-SOURCE-001",
        "scheme_id": scheme_id,
        "title": "Illustrative Government Guideline",
        "department": "Illustrative Department",
        "source_type": "government_guideline",
        "source_status": source_status,
        "source_url": source_url,
        "retrieved_at": datetime.now(UTC),
        "reviewed_on": reviewed_on or today,
        "evidence_note": "Test evidence only.",
    })


def test_approved_scheme_with_current_source_is_approved():
    scheme = make_scheme()
    source = make_source()

    result = evaluate_scheme_publication(scheme, [source])

    assert result.status == "approved"
    assert result.qualifying_source_ids == ["TEST-SOURCE-001"]


def test_scheme_without_publication_approval_is_pending():
    scheme = make_scheme(approval_status=None)
    source = make_source()

    result = evaluate_scheme_publication(scheme, [source])

    assert result.status == "pending"


def test_explicitly_blocked_scheme_is_blocked():
    scheme = make_scheme(approval_status="blocked")
    source = make_source()

    result = evaluate_scheme_publication(scheme, [source])

    assert result.status == "blocked"


def test_conflicting_source_blocks_even_when_current_source_exists():
    scheme = make_scheme()

    current_source = make_source()

    conflicting_source = make_source(
        source_status="conflicting"
    ).model_copy(update={
        "source_id": "TEST-SOURCE-002",
    })

    result = evaluate_scheme_publication(
        scheme,
        [current_source, conflicting_source],
    )

    assert result.status == "blocked"


def test_stale_current_source_does_not_qualify():
    scheme = make_scheme()

    stale_source = make_source(
        reviewed_on=date.today() - timedelta(days=366)
    )

    result = evaluate_scheme_publication(
        scheme,
        [stale_source],
    )

    assert result.status == "pending"


def test_source_for_another_scheme_does_not_qualify():
    scheme = make_scheme()

    unrelated_source = make_source(
        scheme_id="ANOTHER-SCHEME-001"
    )

    result = evaluate_scheme_publication(
        scheme,
        [unrelated_source],
    )

    assert result.status == "pending"


def test_untrusted_current_source_does_not_qualify():
    scheme = make_scheme()

    untrusted_source = make_source(
        source_url="https://example.com/guideline"
    )

    result = evaluate_scheme_publication(
        scheme,
        [untrusted_source],
    )

    assert result.status == "pending"


def test_eligibility_withholds_official_scheme_with_malformed_evidence():
    scheme = make_scheme().model_dump(mode="json")
    scheme["source_evidence"] = [{"source_id": "incomplete"}]

    result = eligibility_agent({"schemes": [scheme], "profile": {}})

    match = result["matches"][0]
    assert match["assessment"] == "publication_pending"
    assert match["checks"] == []


def test_eligibility_evaluates_approved_official_scheme():
    scheme = make_scheme().model_dump(mode="json")
    scheme["source_evidence"] = [
        make_source().model_dump(mode="json")
    ]

    result = eligibility_agent({"schemes": [scheme], "profile": {}})

    assert result["matches"][0]["assessment"] == "potentially_eligible"
