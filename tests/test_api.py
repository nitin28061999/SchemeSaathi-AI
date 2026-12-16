
from uuid import UUID

from fastapi.testclient import TestClient

from app.api import routes
from app.main import app

client = TestClient(app)


def complete_profile():
    return {
        "name": "Test",
        "state": "Rajasthan",
        "occupation": "farmer",
        "age": 30,
        "annual_income_inr": 100000,
        "land_holding_acres": 1,
        "preferred_language": "English",
        "consent": True,
    }


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_assist_requires_consent():
    payload = complete_profile()
    payload["consent"] = False

    response = client.post("/api/v1/assist", json=payload)

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Please provide consent before processing this profile."
    )


def test_assist_does_not_run_workflow_without_consent(monkeypatch):
    workflow_called = False

    def fake_workflow(*args, **kwargs):
        nonlocal workflow_called
        workflow_called = True
        raise AssertionError("Workflow must not run without consent.")

    monkeypatch.setattr(routes, "run_assistance", fake_workflow)

    payload = complete_profile()
    payload["consent"] = False

    response = client.post("/api/v1/assist", json=payload)

    assert response.status_code == 400
    assert not workflow_called


def test_assist_returns_demo_warning_and_document_metadata():
    response = client.post(
        "/api/v1/assist",
        json=complete_profile()
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "completed_demo"
    assert data["profile_complete"] is True
    assert len(data["potential_matches"]) == 2

    assert "synthetic" in data["safety_notice"].lower()
    assert len(data["workflow_trace"]) == 6

    # Verify the case ID is a valid UUID.
    UUID(data["case_id"])

    # Verify document metadata is included in the API response.
    assert len(data["document_details"]) > 0

    for document in data["document_details"]:
        assert "name" in document
        assert "requirement_status" in document
        assert "evidence_note" in document
        assert document["requirement_status"] == "unverified"


def test_assist_requests_missing_required_information():
    payload = complete_profile()
    payload["occupation"] = None
    payload["age"] = None

    response = client.post("/api/v1/assist", json=payload)

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "needs_clarification"
    assert data["profile_complete"] is False
    assert "Occupation" in data["missing_information"]
    assert "Age" in data["missing_information"]

    assert data["potential_matches"] == []
    assert data["document_checklist"] == []
    assert data["document_details"] == []

    assert any(
        "Clarification Agent" in step
        for step in data["workflow_trace"]
    )


def test_assist_rejects_invalid_profile_input():
    payload = complete_profile()
    payload["age"] = "not-a-number"

    response = client.post("/api/v1/assist", json=payload)

    assert response.status_code == 422

def test_assist_returns_no_matches_when_discovery_finds_none(monkeypatch):
    def fake_workflow(profile, case_id):
        return {
            "profile_complete": True,
            "missing_information": [],
            "recommended_information": [],
            "matches": [],
            "document_checklist": [],
            "document_details": [],
            "next_steps": [],
            "summary": "No matching records found.",
            "trace": ["Test workflow: no matches."],
        }

    monkeypatch.setattr(routes, "run_assistance", fake_workflow)

    response = client.post(
        "/api/v1/assist",
        json=complete_profile()
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "no_matches"
    assert data["profile_complete"] is True
    assert data["potential_matches"] == []
    assert data["document_checklist"] == []
    assert data["document_details"] == []
    assert "no matching records" in data["summary"].lower()


def test_assist_rejects_negative_income():
    payload = complete_profile()
    payload["annual_income_inr"] = -1

    response = client.post("/api/v1/assist", json=payload)

    assert response.status_code == 422


def test_assist_rejects_negative_landholding():
    payload = complete_profile()
    payload["land_holding_acres"] = -0.5

    response = client.post("/api/v1/assist", json=payload)

    assert response.status_code == 422


def test_assist_rejects_age_above_120():
    payload = complete_profile()
    payload["age"] = 121

    response = client.post("/api/v1/assist", json=payload)

    assert response.status_code == 422
