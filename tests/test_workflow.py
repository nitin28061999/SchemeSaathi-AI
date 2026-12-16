
from app.agents import discovery
from app.services.workflow import run_assistance


def complete_profile():
    return {
        "name": "Test Citizen",
        "state": "Rajasthan",
        "occupation": "farmer",
        "age": 34,
        "annual_income_inr": 200000,
        "land_holding_acres": 3,
        "preferred_language": "English",
        "consent": True,
    }


def test_incomplete_profile_routes_to_clarification():
    # sourcery skip: invert-any-all
    profile = complete_profile()
    profile["occupation"] = None
    profile["age"] = None

    result = run_assistance(profile, "TEST-CASE-001")

    assert result["profile_complete"] is False # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert "Occupation" in result["missing_information"] # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert "Age" in result["missing_information"] # pyright: ignore[reportTypedDictNotRequiredAccess]

    # Discovery and later agents must not execute.
    assert result.get("schemes", []) == []
    assert result.get("matches", []) == []
    assert result.get("document_checklist", []) == []

    assert any(
        "Clarification Agent" in step
        for step in result["trace"] # pyright: ignore[reportTypedDictNotRequiredAccess]
    )

    assert not any(
        "Discovery Agent" in step
        for step in result["trace"] # pyright: ignore[reportTypedDictNotRequiredAccess]
    )


def test_complete_profile_executes_all_workflow_stages():
    result = run_assistance(
        complete_profile(),
        "TEST-CASE-002"
    )

    assert result["profile_complete"] is True # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert len(result["schemes"]) == 2 # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert len(result["matches"]) == 2 # pyright: ignore[reportTypedDictNotRequiredAccess]

    assert result["document_checklist"] # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert result["document_details"] # pyright: ignore[reportGeneralTypeIssues]
    assert result["next_steps"] # pyright: ignore[reportTypedDictNotRequiredAccess]

    expected_agents = [
        "Intake Agent",
        "Discovery Agent",
        "Eligibility Agent",
        "Document Agent",
        "Tracking Agent",
    ]

    for agent in expected_agents:
        assert any(
            agent in step
            for step in result["trace"] # pyright: ignore[reportTypedDictNotRequiredAccess]
        ), f"{agent} did not execute."


def test_complete_profile_with_no_matching_records(monkeypatch):
    monkeypatch.setattr(
        discovery,
        "load_schemes",
        lambda: []  # noqa: PIE807
    )

    result = run_assistance(
        complete_profile(),
        "TEST-CASE-003"
    )

    assert result["profile_complete"] is True # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert result["schemes"] == [] # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert result["matches"] == [] # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert result["document_checklist"] == [] # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert result["document_details"] == [] # pyright: ignore[reportGeneralTypeIssues]

    assert any(
        "Discovery Agent: retrieved 0 matching records"
        in step
        for step in result["trace"] # pyright: ignore[reportTypedDictNotRequiredAccess]
    )

    # The workflow should still complete its later stages.
    assert any(
        "Tracking Agent" in step
        for step in result["trace"] # pyright: ignore[reportTypedDictNotRequiredAccess]
    )


def test_missing_optional_information_is_not_assumed():
    profile = complete_profile()
    profile["annual_income_inr"] = None
    profile["land_holding_acres"] = None

    result = run_assistance(
        profile,
        "TEST-CASE-004"
    )

    assert result["profile_complete"] is True # pyright: ignore[reportTypedDictNotRequiredAccess]

    assert "Annual household income" in (
        result["recommended_information"]
    ) # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert "Landholding in acres" in (
        result["recommended_information"]
    ) # pyright: ignore[reportTypedDictNotRequiredAccess]

    first_match = next(
        match
        for match in result["matches"] # pyright: ignore[reportTypedDictNotRequiredAccess]
        if match["scheme_id"] == "DEMO-FARM-001"
    )

    assert first_match["assessment"] == (
        "insufficient_information"
    )

    assert "Annual income" in first_match["unknown_criteria"]
    assert "Landholding" in first_match["unknown_criteria"]

    assert all(
        check["result"] is not None
        for check in first_match["checks"]
    )
