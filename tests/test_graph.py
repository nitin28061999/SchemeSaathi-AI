
from app.services.graph import run_assistance


def test_langgraph_routes_incomplete_profile_to_clarification():
    profile = {
        "state": "Rajasthan",
        "occupation": None,
        "age": None,
        "consent": True,
    }

    result = run_assistance(profile, "GRAPH-TEST-001")

    assert result["case_id"] == "GRAPH-TEST-001"
    assert result["profile_complete"] is False

    assert "Occupation" in result["missing_information"]
    assert "Age" in result["missing_information"]

    assert any(
        "Clarification Agent" in step
        for step in result["trace"]
    )

    assert not any(
        "Discovery Agent" in step
        for step in result["trace"]
    )

    assert len(result.get("next_steps", [])) > 0

    assert not any(
        "Tracking Agent" in step
        for step in result["trace"]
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

    assert result["case_id"] == "GRAPH-TEST-002"
    assert result["profile_complete"] is True

    assert len(result["schemes"]) > 0
    assert "matches" in result

    assert "document_checklist" in result
    assert "document_details" in result
    assert len(result["next_steps"]) > 0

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
            for step in result["trace"]
        ), f"{agent} was not executed"
