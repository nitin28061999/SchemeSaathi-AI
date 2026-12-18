from uuid import UUID

from fastapi.testclient import TestClient

from app.api import routes
from app.main import app
from app.services.case_store import CaseStore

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


def test_liveness():
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_readiness_when_database_available(monkeypatch):
    monkeypatch.setattr(
        routes.case_store,
        "health_check",
        lambda: True,
    )

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "database": "available",
    }


def test_readiness_when_database_unavailable(monkeypatch):
    monkeypatch.setattr(
        routes.case_store,
        "health_check",
        lambda: False,
    )

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database is unavailable."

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



def test_assist_returns_demo_warning_and_document_metadata(monkeypatch):
    def fake_workflow(profile, case_id):
        return {
            "profile_complete": True,
            "missing_information": [],
            "recommended_information": [],
            "matches": [
                {"scheme_name": "Demo Scheme A"},
                {"scheme_name": "Demo Scheme B"},
            ],
            "document_checklist": ["Aadhaar Card"],
            "document_details": [
                {
                    "name": "Aadhaar Card",
                    "requirement_status": "unverified",
                    "evidence_note": "Demo document metadata; verify with the department.",
                }
            ],
            "next_steps": ["Verify the scheme details with the department."],
            "summary": "Two synthetic demo records matched.",
            "trace": [
                "Intake Agent",
                "Discovery Agent",
                "Eligibility Agent",
                "Document Agent",
                "Guidance Agent",
                "Safety Review",
            ],
        }

    monkeypatch.setattr(routes, "run_assistance", fake_workflow)

    response = client.post(
        "/api/v1/assist",
        json=complete_profile(),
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


def test_assist_requests_missing_required_information(monkeypatch):
    def fake_workflow(profile, case_id):
        return {
            "profile_complete": False,
            "missing_information": ["Occupation", "Age"],
            "recommended_information": [
                "Annual household income",
                "Landholding in acres",
            ],
            "matches": [],
            "document_checklist": [],
            "document_details": [],
            "next_steps": [
                "Please provide your occupation and age to continue."
            ],
            "summary": "Additional profile information is required.",
            "trace": [
                "Intake Agent",
                "Clarification Agent",
            ],
        }

    monkeypatch.setattr(routes, "run_assistance", fake_workflow)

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

def test_assist_returns_safe_error_when_workflow_fails(monkeypatch):
    def failing_workflow(profile, case_id):
        raise RuntimeError("Internal database credentials leaked")

    monkeypatch.setattr(
        routes,
        "run_assistance",
        failing_workflow
    )

    response = client.post(
        "/api/v1/assist",
        json=complete_profile()
    )

    assert response.status_code == 500

    data = response.json()

    assert data["detail"] == (
        "Unable to process your request at this time."
    )

    assert "credentials" not in response.text.lower()
    assert "database" not in response.text.lower()

def test_assist_logs_safe_case_reference_without_sensitive_details(
    monkeypatch,
    caplog
):
    def failing_workflow(profile, case_id):
        raise RuntimeError("SECRET_DATABASE_PASSWORD")

    monkeypatch.setattr(
        routes,
        "run_assistance",
        failing_workflow
    )

    import logging

    with caplog.at_level(logging.ERROR):
        response = client.post(
            "/api/v1/assist",
            json=complete_profile()
        )

    assert response.status_code == 500

    assert "Assistance workflow failed" in caplog.text
    assert "Case ID:" in caplog.text

    assert "SECRET_DATABASE_PASSWORD" not in caplog.text
    assert "Test" not in caplog.text
    assert "Rajasthan" not in caplog.text

def test_continue_assist_with_valid_token(
    monkeypatch,
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "continuation.db"),
        encryption_key=test_encryption_key,
    )
    monkeypatch.setattr(routes, "case_store", store)

    case_id = "case-continuation-001"
    token = "test-continuation-secret-token"

    original_profile = {
        "name": "Demo Citizen",
        "state": "Rajasthan",
        "occupation": None,
        "age": None,
        "consent": True,
    }

    store.create_case(case_id, token, original_profile)

    captured = {}

    def fake_workflow(profile, received_case_id):
        captured["profile"] = profile
        captured["case_id"] = received_case_id

        return {
            "profile_complete": False,
            "matches": [],
            "missing_information": ["Annual household income"],
            "recommended_information": [],
            "document_checklist": [],
            "document_details": [],
            "next_steps": [],
            "trace": ["intake", "clarification"],
            "summary": "Please provide annual household income.",
        }

    monkeypatch.setattr(routes, "run_assistance", fake_workflow)

    response = client.post(
        f"/api/v1/assist/{case_id}/continue",
        json={
            "access_token": token,
            "consent": True,
            "updates": {
                "occupation": "farmer",
                "age": 34,
            },
        },
    )

    assert response.status_code == 200
    assert response.json()["case_id"] == case_id
    assert response.json()["status"] == "needs_clarification"
    new_token = response.json()["continuation_token"]
    assert new_token is not None
    assert new_token != token

    assert captured["case_id"] == case_id
    assert captured["profile"]["name"] == "Demo Citizen"
    assert captured["profile"]["state"] == "Rajasthan"
    assert captured["profile"]["occupation"] == "farmer"
    assert captured["profile"]["age"] == 34

    assert store.get_case(case_id, token) is None
    saved = store.get_case(case_id, new_token)

    assert saved is not None
    assert saved["profile"]["occupation"] == "farmer"
    assert saved["profile"]["age"] == 34


def test_continue_assist_rejects_wrong_token(
    monkeypatch,
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "continuation.db"),
        encryption_key=test_encryption_key,
    )
    monkeypatch.setattr(routes, "case_store", store)

    case_id = "case-invalid-token"

    store.create_case(
        case_id,
        "correct-continuation-token",
        {"name": "Demo Citizen", "consent": True},
    )

    def should_not_run(profile, received_case_id):
        raise AssertionError("Workflow must not run for invalid credentials")

    monkeypatch.setattr(routes, "run_assistance", should_not_run)

    response = client.post(
        f"/api/v1/assist/{case_id}/continue",
        json={
            "access_token": "incorrect-continuation-token",
            "consent": True,
            "updates": {"age": 34},
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Case not found or access credentials are invalid."
    )


def test_continue_assist_rejects_unknown_case(
    monkeypatch,
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "continuation.db"),
        encryption_key=test_encryption_key,
    )
    monkeypatch.setattr(routes, "case_store", store)

    response = client.post(
        "/api/v1/assist/unknown-case/continue",
        json={
            "access_token": "valid-looking-continuation-token",
            "consent": True,
            "updates": {"age": 34},
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Case not found or access credentials are invalid."
    )


def test_continue_assist_preserves_existing_profile_fields(
    monkeypatch,
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "continuation.db"),
        encryption_key=test_encryption_key,
    )
    monkeypatch.setattr(routes, "case_store", store)

    case_id = "case-preserve-fields"
    token = "preserve-fields-continuation-token"

    original_profile = {
        "name": "Demo Citizen",
        "state": "Rajasthan",
        "occupation": "farmer",
        "age": 30,
        "annual_income_inr": 100000,
        "consent": True,
    }

    store.create_case(case_id, token, original_profile)

    def fake_workflow(profile, received_case_id):
        assert received_case_id == case_id
        assert profile["name"] == "Demo Citizen"
        assert profile["state"] == "Rajasthan"
        assert profile["occupation"] == "farmer"
        assert profile["annual_income_inr"] == 100000
        assert profile["age"] == 35

        return {
            "profile_complete": False,
            "matches": [],
            "missing_information": [],
            "recommended_information": [],
            "document_checklist": [],
            "document_details": [],
            "next_steps": [],
            "trace": [],
            "summary": "Updated profile processed.",
        }

    monkeypatch.setattr(routes, "run_assistance", fake_workflow)

    response = client.post(
        f"/api/v1/assist/{case_id}/continue",
        json={
            "access_token": token,
            "consent": True,
            "updates": {"age": 35},
        },
    )

    assert response.status_code == 200

    new_token = response.json()["continuation_token"]
    assert new_token is not None
    assert store.get_case(case_id, token) is None

    saved = store.get_case(case_id, new_token)

    assert saved is not None
    assert saved["profile"]["name"] == "Demo Citizen"
    assert saved["profile"]["state"] == "Rajasthan"
    assert saved["profile"]["occupation"] == "farmer"
    assert saved["profile"]["annual_income_inr"] == 100000
    assert saved["profile"]["age"] == 35


def test_continue_assist_does_not_save_when_workflow_fails(
    monkeypatch,
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "continuation.db"),
        encryption_key=test_encryption_key,
    )
    monkeypatch.setattr(routes, "case_store", store)

    case_id = "case-workflow-failure"
    token = "workflow-failure-continuation-token"

    original_profile = {
        "name": "Demo Citizen",
        "occupation": "farmer",
        "age": None,
        "consent": True,
    }

    store.create_case(case_id, token, original_profile)

    def failing_workflow(profile, received_case_id):
        raise RuntimeError("SECRET_DATABASE_PASSWORD")

    monkeypatch.setattr(routes, "run_assistance", failing_workflow)

    response = client.post(
        f"/api/v1/assist/{case_id}/continue",
        json={
            "access_token": token,
            "consent": True,
            "updates": {"age": 34},
        },
    )

    assert response.status_code == 500
    assert "SECRET_DATABASE_PASSWORD" not in response.text

    saved = store.get_case(case_id, token)

    assert saved is not None
    assert saved["profile"] == original_profile


def test_continue_assist_does_not_rotate_token_when_workflow_fails(
    monkeypatch,
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "rotation-failure.db"),
        encryption_key=test_encryption_key,
    )
    monkeypatch.setattr(routes, "case_store", store)

    case_id = "case-rotation-failure"
    token = "rotation-failure-continuation-token"
    original_profile = {
        "name": "Demo Citizen",
        "occupation": "farmer",
        "age": None,
        "consent": True,
    }

    store.create_case(case_id, token, original_profile)

    def failing_workflow(profile, received_case_id):
        raise RuntimeError("Simulated workflow failure")

    monkeypatch.setattr(routes, "run_assistance", failing_workflow)

    response = client.post(
        f"/api/v1/assist/{case_id}/continue",
        json={
            "access_token": token,
            "consent": True,
            "updates": {"age": 34},
        },
    )

    assert response.status_code == 500

    # Original token must remain valid.
    saved = store.get_case(case_id, token)
    assert saved is not None
    assert saved["profile"] == original_profile
