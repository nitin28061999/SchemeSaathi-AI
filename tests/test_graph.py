
from app.services.graph import run_assistance


def test_langgraph_routes_incomplete_profile_to_clarification():
    profile = {
        "state": "Rajasthan",
        "occupation": None,
        "age": None,
        "consent": True,
    }

    result = run_assistance(profile, "GRAPH-TEST-001")

    assert result.get("case_id") == "GRAPH-TEST-001"
    assert result.get("profile_complete") is False

    missing_information = result.get("missing_information", [])
    assert "Occupation" in missing_information
    assert "Age" in missing_information

    assert any(
        "Clarification Agent" in step
        for step in result.get("trace", [])
    )

    assert all(
        "Discovery Agent" not in step
        for step in result.get("trace", [])
    )

    assert len(result.get("next_steps", [])) > 0

    assert all(
        "Tracking Agent" not in step
        for step in result.get("trace", [])
    )


def test_langgraph_executes_complete_profile_workflow():
    profile = {
        "state": "Rajasthan",
        "occupation": "farmer",
        "age": 34,
        "annual_income_inr": 200000,
        "land_holding_acres": 2,
        "consent": True,
    }

    result = run_assistance(profile, "GRAPH-TEST-002")

    assert result.get("case_id") == "GRAPH-TEST-002"
    assert result.get("profile_complete") is True

    assert len(result.get("schemes", [])) > 0
    assert "matches" in result

    assert "document_checklist" in result
    assert "document_details" in result
    assert len(result.get("next_steps", [])) > 0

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
            for step in result.get("trace", [])
        ), f"{agent} was not executed"
