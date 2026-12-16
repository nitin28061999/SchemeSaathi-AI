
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
