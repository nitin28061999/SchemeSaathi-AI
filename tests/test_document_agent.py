
from datetime import date, datetime

from app.agents.documents import document_agent, extract_document_name  # pyright: ignore[reportAttributeAccessIssue]


def test_extract_document_name_from_string():
    assert extract_document_name("Identity proof") == "Identity proof"


def test_extract_document_name_from_structured_record():
    document = {
        "name": "Landholding record",
        "requirement_status": "unverified",
    }

    assert extract_document_name(document) == "Landholding record"


def test_empty_document_name_is_ignored():
    assert extract_document_name("") is None
    assert extract_document_name({"name": ""}) is None


def test_document_agent_supports_mixed_document_formats():
    state = {
        "schemes": [
            {
                "scheme_id": "DEMO-001",
                "documents": [
                    "Identity proof",
                    {
                        "name": "Landholding record",
                        "requirement_status": "unverified",
                    },
                ],
            }
        ],
        "matches": [
            {
                "scheme_id": "DEMO-001",
                "assessment": "potentially_eligible",
            }
        ],
        "trace": [],
    }

    result = document_agent(state) # pyright: ignore[reportArgumentType]

    assert result["document_checklist"] == [ # pyright: ignore[reportTypedDictNotRequiredAccess]
        "Identity proof",
        "Landholding record",
    ]


def test_document_agent_excludes_non_matching_schemes():
    state = {
        "schemes": [
            {
                "scheme_id": "DEMO-001",
                "documents": ["Identity proof"],
            }
        ],
        "matches": [
            {
                "scheme_id": "DEMO-001",
                "assessment": "criteria_not_met",
            }
        ],
        "trace": [],
    }

    result = document_agent(state) # pyright: ignore[reportArgumentType]

    assert result["document_checklist"] == [] # pyright: ignore[reportTypedDictNotRequiredAccess]


def test_document_agent_excludes_unapproved_official_scheme_documents():
    state = {
        "schemes": [
            {
                "scheme_id": "OFFICIAL-001",
                "name": "Official scheme",
                "state": "Rajasthan",
                "occupation": ["farmer"],
                "source_type": "official",
                "source_name": "Department",
                "source_checked_on": "2026-01-01",
                "verification_status": "unverified",
                "evidence_note": "Not yet verified.",
                "is_demo": False,
                "source_evidence": [],
                "documents": ["Identity proof"],
            }
        ],
        "matches": [
            {
                "scheme_id": "OFFICIAL-001",
                "assessment": "potentially_eligible",
            }
        ],
        "trace": [],
    }

    result = document_agent(state) # pyright: ignore[reportArgumentType]

    assert result["document_checklist"] == [] # pyright: ignore[reportTypedDictNotRequiredAccess]


def test_document_agent_removes_duplicate_documents():
    state = {
        "schemes": [
            {
                "scheme_id": "DEMO-001",
                "documents": ["Identity proof"],
            },
            {
                "scheme_id": "DEMO-002",
                "documents": ["Identity proof"],
            },
        ],
        "matches": [
            {
                "scheme_id": "DEMO-001",
                "assessment": "potentially_eligible",
            },
            {
                "scheme_id": "DEMO-002",
                "assessment": "insufficient_information",
            },
        ],
        "trace": [],
    }

    result = document_agent(state) # pyright: ignore[reportArgumentType]

    assert result["document_checklist"] == ["Identity proof"] # pyright: ignore[reportTypedDictNotRequiredAccess]
def test_document_agent_blocks_approved_scheme_with_conflicting_evidence():
    state = {
        "schemes": [
            {
                "scheme_id": "OFFICIAL-002",
                "name": "Official scheme",
                "state": "Rajasthan",
                "occupation": ["farmer"],
                "source_type": "official",
                "source_name": "Rajasthan Department",
                "source_url": "https://department.rajasthan.gov.in/scheme",
                "source_checked_on": date.today().isoformat(),
                "verification_status": "verified",
                "verification_method": "manual_review",
                "verification_evidence": "Reviewed official scheme record.",
                "department": "Rajasthan Department",
                "evidence_note": "Verified record.",
                "is_demo": False,
                "publication_approval": {
                    "status": "approved",
                    "approved_by": "Reviewer",
                    "approved_on": date.today().isoformat(),
                    "approval_reference": "APP-001",
                    "reconciliation_evidence": "Reconciliation completed.",
                },
                "source_evidence": [
                    {
                        "source_id": "SRC-CURRENT",
                        "scheme_id": "OFFICIAL-002",
                        "title": "Current scheme page",
                        "department": "Rajasthan Department",
                        "source_type": "government_portal",
                        "source_status": "current",
                        "source_url": "https://department.rajasthan.gov.in/current",
                        "retrieved_at": datetime.now().astimezone().isoformat(),
                        "reviewed_on": date.today().isoformat(),
                        "evidence_note": "Current source.",
                    },
                    {
                        "source_id": "SRC-CONFLICT",
                        "scheme_id": "OFFICIAL-002",
                        "title": "Conflicting scheme page",
                        "department": "Rajasthan Department",
                        "source_type": "government_portal",
                        "source_status": "conflicting",
                        "source_url": "https://department.rajasthan.gov.in/conflict",
                        "retrieved_at": datetime.now().astimezone().isoformat(),
                        "evidence_note": "Unresolved conflicting terms.",
                    },
                ],
                "documents": ["Identity proof"],
            }
        ],
        "matches": [
            {
                "scheme_id": "OFFICIAL-002",
                "assessment": "potentially_eligible",
            }
        ],
        "trace": [],
    }

    result = document_agent(state)  # pyright: ignore[reportArgumentType]

    assert result["document_checklist"] == []  # pyright: ignore[reportTypedDictNotRequiredAccess]


def test_document_agent_allows_approved_official_scheme_with_current_evidence():
    state = {
        "schemes": [
            {
                "scheme_id": "OFFICIAL-003",
                "name": "Verified official scheme",
                "state": "Rajasthan",
                "occupation": ["farmer"],
                "source_type": "official",
                "source_name": "Rajasthan Department",
                "source_url": "https://department.rajasthan.gov.in/scheme",
                "source_checked_on": date.today().isoformat(),
                "verification_status": "verified",
                "verification_method": "manual_review",
                "verification_evidence": "Reviewed official scheme record.",
                "department": "Rajasthan Department",
                "evidence_note": "Verified record.",
                "is_demo": False,
                "publication_approval": {
                    "status": "approved",
                    "approved_by": "Reviewer",
                    "approved_on": date.today().isoformat(),
                    "approval_reference": "APP-002",
                    "reconciliation_evidence": "Reconciliation completed.",
                },
                "source_evidence": [
                    {
                        "source_id": "SRC-APPROVED",
                        "scheme_id": "OFFICIAL-003",
                        "title": "Current scheme page",
                        "department": "Rajasthan Department",
                        "source_type": "government_portal",
                        "source_status": "current",
                        "source_url": "https://department.rajasthan.gov.in/current",
                        "retrieved_at": datetime.now().astimezone().isoformat(),
                        "reviewed_on": date.today().isoformat(),
                        "evidence_note": "Current source reviewed.",
                    }
                ],
                "documents": ["Identity proof"],
            }
        ],
        "matches": [
            {
                "scheme_id": "OFFICIAL-003",
                "assessment": "potentially_eligible",
            }
        ],
        "trace": [],
    }

    result = document_agent(state)  # pyright: ignore[reportArgumentType]

    assert result["document_checklist"] == ["Identity proof"]  # pyright: ignore[reportTypedDictNotRequiredAccess]
