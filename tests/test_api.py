from fastapi.testclient import TestClient
from backend.api.main import app
import time

client = TestClient(app)

def test_health_check():
    response = client.get("/api/system/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "twins_active" in data

def test_ingest_valid_payload():
    payload = {
        "outlet_id": "TEST_OUTLET",
        "timestamp": time.time() * 1000,
        "ph": 7.5,
        "ec_uScm": 500.0,
        "turbidity_ntu": 10.0,
        "do_mgL": 8.0,
        "temp_c": 25.0,
        "flow_m3_per_h": 100.0
    }
    response = client.post("/ingest", json=payload)
    assert response.status_code == 200
    assert response.json()["status"] == "success"

def test_ingest_invalid_ph():
    payload = {
        "outlet_id": "TEST_OUTLET",
        "timestamp": time.time() * 1000,
        "ph": 15.0, # Invalid pH
        "ec_uScm": 500.0,
        "turbidity_ntu": 10.0,
        "do_mgL": 8.0,
        "temp_c": 25.0,
        "flow_m3_per_h": 100.0
    }
    response = client.post("/ingest", json=payload)
    assert response.status_code == 422 # Unprocessable Entity
