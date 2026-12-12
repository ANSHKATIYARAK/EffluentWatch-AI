"""
EffluentWatch AI - API server.

    python -m backend.api.main          (or run.bat / run.sh)

Serves the dashboard at http://127.0.0.1:5000 and the API under the same origin.
"""
from __future__ import annotations

import asyncio
import csv
import io
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Deque, Dict, Optional

import uvicorn
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.core.config import get_settings
from backend.core.logging import logger
from backend.digital_twin.engine import OutletAIEngine
from backend.models.inference import ensure_loaded, model_card
from backend.replay import OUTLETS, ReplayFeed

VERSION = "2.0.0"
settings = get_settings()

engines: Dict[str, OutletAIEngine] = {}
latest: Dict[str, Dict[str, Any]] = {}
history: Deque[Dict[str, Any]] = deque(maxlen=5000)
events: Deque[Dict[str, Any]] = deque(maxlen=200)
feed: Optional[ReplayFeed] = None
started_at = time.time()


class ReadingIn(BaseModel):
    outlet_id: str = Field(..., min_length=1, max_length=64)
    timestamp: Optional[float] = Field(None, description="Unix time in ms; server time if omitted")
    ph: float = Field(..., ge=0, le=14)
    ec_uScm: float = Field(..., ge=0, le=100000, description="Conductivity, uS/cm")
    tss_mgL: float = Field(..., ge=0, le=100000, description="Total suspended solids, mg/L")
    flow_m3_per_day: Optional[float] = Field(None, ge=0)


def process(outlet_id: str, reading: Dict[str, Any], source: str) -> Dict[str, Any]:
    if outlet_id not in engines:
        engines[outlet_id] = OutletAIEngine(outlet_id, settings.limits())
    summary = engines[outlet_id].update(reading)
    ts = reading.get("timestamp") or time.time() * 1000
    meta = {k: v for k, v in OUTLETS.get(outlet_id, {"name": outlet_id, "desc": "Field sensor"}).items()
            if k in ("name", "desc", "stage")}

    prev = latest.get(outlet_id, {}).get("summary", {}).get("risk_level", "NORMAL")
    if summary["risk_level"] != prev:
        events.appendleft({
            "ts": ts, "outlet_id": outlet_id, "from": prev, "to": summary["risk_level"],
            "reason": summary["reasons"][0], "injected": bool(reading.get("injected")),
        })

    latest[outlet_id] = {
        "outlet": {"id": outlet_id, **meta},
        "payload": {k: reading.get(k) for k in (
            "ph", "ec_uScm", "tss_mgL", "flow_m3_per_day", "lab_cod_mgL", "lab_bod_mgL",
            "source_day", "injected")},
        "source": source,
        "summary": summary,
        "updated_at": ts,
    }
    history.append({
        "ts": ts, "outlet_id": outlet_id, "source": source,
        "source_day": reading.get("source_day"), "injected": bool(reading.get("injected")),
        "ph": reading["ph"], "ec_uScm": reading["ec_uScm"], "tss_mgL": reading["tss_mgL"],
        "cod_pred": summary["cod_pred"], "cod_low": summary["cod_low"],
        "cod_high": summary["cod_high"], "lab_cod_mgL": reading.get("lab_cod_mgL"),
        "bod_pred": summary["bod_pred"], "lab_bod_mgL": reading.get("lab_bod_mgL"),
        "anomaly_score": summary["anomaly_score"], "risk_level": summary["risk_level"],
        "reason": summary["reasons"][0],
    })
    return summary


async def replay_loop():
    while True:
        for outlet_id, reading in feed.next():
            reading["timestamp"] = time.time() * 1000
            try:
                process(outlet_id, reading, "replay")
            except Exception:  # keep the feed alive; log the bad reading
                logger.exception("replay reading failed for %s", outlet_id)
        await asyncio.sleep(settings.replay_interval_s)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global feed
    ensure_loaded()  # fail fast if models are missing
    task = None
    if settings.replay:
        feed = ReplayFeed()
        task = asyncio.create_task(replay_loop())
        logger.info("Replaying held-out UCI plant data for %d outlets", len(feed.series))
    yield
    if task:
        task.cancel()


app = FastAPI(title="EffluentWatch AI API", version=VERSION, lifespan=lifespan)


@app.post("/ingest")
async def ingest(reading: ReadingIn, x_ingest_token: Optional[str] = Header(None)):
    """Endpoint for real field sensors."""
    if settings.ingest_token and x_ingest_token != settings.ingest_token:
        raise HTTPException(status_code=401, detail="Invalid ingest token")
    summary = process(reading.outlet_id, reading.model_dump(), "sensor")
    return {"status": "success", "risk_summary": summary}


@app.get("/outlets/status")
async def all_status():
    return latest


@app.get("/outlets/{outlet_id}/status")
async def outlet_status(outlet_id: str):
    if outlet_id not in latest:
        raise HTTPException(status_code=404, detail="Outlet not found or no data yet")
    return latest[outlet_id]


@app.get("/outlets/{outlet_id}/history")
async def outlet_history(outlet_id: str, limit: int = 60):
    rows = [h for h in history if h["outlet_id"] == outlet_id]
    return rows[-max(1, min(limit, 1000)):]


@app.get("/api/events")
async def recent_events(limit: int = 30):
    return list(events)[: max(1, min(limit, 200))]


@app.get("/api/model-card")
async def get_model_card():
    return model_card()


@app.get("/api/system/health")
async def health():
    return {
        "status": "ok",
        "version": VERSION,
        "models_loaded": True,
        "outlets_active": len(engines),
        "data_source": "replay of real held-out UCI plant data" if settings.replay else "live sensors",
        "limits": settings.limits(),
        "uptime_s": int(time.time() - started_at),
    }


@app.get("/api/export/csv", response_class=PlainTextResponse)
async def export_csv():
    """Compliance log: every reading, the AI estimate, its range, lab truth if known, and the decision."""
    buf = io.StringIO()
    cols = ["ts", "outlet_id", "source", "source_day", "injected", "ph", "ec_uScm", "tss_mgL",
            "cod_pred", "cod_low", "cod_high", "lab_cod_mgL", "bod_pred", "lab_bod_mgL",
            "anomaly_score", "risk_level", "reason"]
    w = csv.DictWriter(buf, fieldnames=cols)
    w.writeheader()
    for row in history:
        w.writerow(row)
    return PlainTextResponse(buf.getvalue(), headers={
        "Content-Disposition": "attachment; filename=effluentwatch_compliance_log.csv"})


@app.post("/demo/inject-discharge")
async def demo_inject(outlet_id: str = "OUTLET_A"):
    """Demo only: overlay a SIMULATED discharge signature on the next few real readings."""
    if not feed or not feed.schedule_injection(outlet_id):
        raise HTTPException(status_code=400, detail="Replay is off or outlet unknown")
    return {"status": "scheduled", "outlet_id": outlet_id, "simulated": True}


@app.post("/demo/reset")
async def demo_reset():
    latest.clear()
    history.clear()
    events.clear()
    engines.clear()
    if feed:
        feed.reset()
    return {"status": "reset"}


FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")


if __name__ == "__main__":
    uvicorn.run("backend.api.main:app", host=settings.api_host, port=settings.api_port)
