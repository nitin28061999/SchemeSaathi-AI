from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_assist_requires_consent():
    payload = {
        "name": "Test", "state": "Rajasthan", "occupation": "farmer",
        "age": 30, "annual_income_inr": 100000, "land_holding_acres": 1,
        "preferred_language": "English", "consent": False
    }
    response = client.post("/api/v1/assist", json=payload)
    assert response.status_code == 400

def test_assist_returns_demo_warning():
    payload = {
        "name": "Test", "state": "Rajasthan", "occupation": "farmer",
        "age": 30, "annual_income_inr": 100000, "land_holding_acres": 1,
        "preferred_language": "English", "consent": True
    }
    response = client.post("/api/v1/assist", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed_demo"
    assert "synthetic" in data["safety_notice"].lower()
    assert len(data["workflow_trace"]) == 6
