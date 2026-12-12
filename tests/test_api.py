import os

os.environ["EW_REPLAY"] = "false"  # tests drive the API directly

from fastapi.testclient import TestClient  # noqa: E402

from backend.api.main import app  # noqa: E402

TYPICAL_TREATED = {"outlet_id": "T1", "ph": 7.6, "ec_uScm": 1600, "tss_mgL": 20}
RAW_SEWAGE = {"outlet_id": "T2", "ph": 7.8, "ec_uScm": 1700, "tss_mgL": 260}
DISCHARGE = {"outlet_id": "T3", "ph": 4.2, "ec_uScm": 5200, "tss_mgL": 900}


def client():
    return TestClient(app)


def test_health_reports_models_and_limits():
    with client() as c:
        r = c.get("/api/system/health").json()
    assert r["status"] == "ok" and r["models_loaded"]
    assert r["limits"]["cod"] == 250.0


def test_model_card_has_real_dataset_metrics():
    with client() as c:
        card = c.get("/api/model-card").json()
    assert "UCI Water Treatment Plant" in card["dataset"]["name"]
    assert card["split"]["method"] == "chronological"
    for m in ("cod", "bod"):
        assert card["models"][m]["mae_mgL"] < card["models"][m]["naive_mae_mgL"]


def test_treated_effluent_is_normal():
    with client() as c:
        s = c.post("/ingest", json=TYPICAL_TREATED).json()["risk_summary"]
    assert s["risk_level"] == "NORMAL"
    assert s["cod_low"] <= s["cod_pred"] <= s["cod_high"]


def test_raw_sewage_breaches_limits():
    with client() as c:
        s = c.post("/ingest", json=RAW_SEWAGE).json()["risk_summary"]
    assert s["risk_level"] in ("WARNING", "CRITICAL")
    assert s["cod_pred"] > 250


def test_discharge_signature_is_critical_and_explained():
    with client() as c:
        s = c.post("/ingest", json=DISCHARGE).json()["risk_summary"]
    assert s["risk_level"] == "CRITICAL"
    assert s["is_anomaly"]
    assert any("pH" in r for r in s["reasons"])


def test_invalid_ph_rejected():
    with client() as c:
        r = c.post("/ingest", json={**TYPICAL_TREATED, "ph": 15})
    assert r.status_code == 422


def test_csv_export_contains_readings():
    with client() as c:
        c.post("/ingest", json=TYPICAL_TREATED)
        text = c.get("/api/export/csv").text
    assert text.splitlines()[0].startswith("ts,outlet_id")
    assert len(text.splitlines()) >= 2
