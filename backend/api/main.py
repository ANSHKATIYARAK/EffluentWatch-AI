from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, Any
import time
import os
import uvicorn
import logging

from backend.digital_twin.engine import OutletAIEngine

logger = logging.getLogger("EffluentWatch-API")

app = FastAPI(title="EffluentWatch AI API")

# In-memory storage of AI engine instances and status
ai_nodes: Dict[str, OutletAIEngine] = {}

latest_status: Dict[str, Any] = {}

from pydantic import BaseModel, Field
from backend.core.logging import logger
from backend.core.config import get_settings

settings = get_settings()

class EffluentReadingIn(BaseModel):
    outlet_id: str
    timestamp: float
    ph: float = Field(..., ge=0, le=14, description="pH must be between 0 and 14")
    ec_uScm: float = Field(..., ge=0, description="Electrical conductivity")
    turbidity_ntu: float = Field(..., ge=0, description="Turbidity in NTU")
    do_mgL: float = Field(..., ge=0, description="Dissolved Oxygen mg/L")
    temp_c: float = Field(..., ge=-10, le=100, description="Temperature C")
    flow_m3_per_h: float = Field(..., ge=0, description="Volumetric flow")

from fastapi.responses import PlainTextResponse

# Setup history data store (Phase 2 Reporting)
data_lake = []

@app.post("/ingest")
async def ingest_sensor_data(payload: EffluentReadingIn):
    outlet_id = payload.outlet_id
    if outlet_id not in ai_nodes:
        # Auto-register new outlet AI Node
        ai_nodes[outlet_id] = OutletAIEngine(outlet_id, {"cod": settings.cod_limit, "bod": settings.bod_limit, "tss": settings.tss_limit})

    engine_node = ai_nodes[outlet_id]
    risk_summary = engine_node.update(payload.dict())
    
    # Store latest status internally
    latest_status[outlet_id] = {
        "payload": payload.dict(),
        "summary": risk_summary,
        "updated_at": time.time()
    }
    
    # Commit to Phase 2 Data Lake for Compliance Export
    data_lake.append({
        "timestamp": payload.timestamp,
        "outlet_id": outlet_id,
        "ph": payload.ph,
        "turbidity": payload.turbidity_ntu,
        "cod_pred": risk_summary["cod_pred"],
        "risk_level": risk_summary["risk_level"]
    })
    
    # Prevent memory blowout
    if len(data_lake) > 10000:
        data_lake.pop(0)
    
    return {"status": "success", "risk_summary": risk_summary}

@app.get("/api/export/csv", response_class=PlainTextResponse)
async def export_data_lake():
    """Phase 2 Regulatory Compliance Export"""
    csv_lines = ["timestamp,outlet_id,ph,turbidity_ntu,cod_pred,risk_level"]
    for row in data_lake[-500:]:  # Export up to last 500 records
        csv_lines.append(f"{row['timestamp']},{row['outlet_id']},{row['ph']},{row['turbidity']},{row['cod_pred']},{row['risk_level']}")
    return "\n".join(csv_lines)

@app.get("/outlets/{outlet_id}/status")
async def get_outlet_status(outlet_id: str):
    if outlet_id not in latest_status:
        raise HTTPException(status_code=404, detail="Outlet not found or no data yet")
    return latest_status[outlet_id]

@app.get("/outlets/status")
async def get_all_status():
    return latest_status

@app.get("/api/system/health")
async def health_check():
    return {
        "status": "ok", 
        "ai_nodes_active": len(ai_nodes), 
        "version": "v1.0.0",
        "uptime_ms": int(time.time() * 1000)
    }

@app.post("/demo/trigger-anomaly")
async def trigger_anomaly(outlet_id: str = "OUTLET_001"):
    if outlet_id not in ai_nodes:
        return {"status": "error", "message": "Outlet not found"}
    
    # Create a synthetic anomalous payload
    payload = {
        "outlet_id": outlet_id,
        "timestamp": time.time() * 1000,
        "ph": 4.5,
        "ec_uScm": 3500.0,
        "turbidity_ntu": 350.0,
        "do_mgL": 3.0,
        "temp_c": 30.0,
        "flow_m3_per_h": 150.0
    }
    
    engine_node = ai_nodes[outlet_id]
    risk_summary = engine_node.update(payload)
    
    latest_status[outlet_id] = {
        "payload": payload,
        "summary": risk_summary,
        "updated_at": time.time()
    }
    return {"status": "success", "message": f"Anomaly triggered on {outlet_id}"}


@app.post("/demo/reset")
async def reset_demo():
    """Clears history and resets AI memory for fresh demo"""
    global latest_status, data_lake, ai_nodes
    latest_status.clear()
    data_lake.clear()
    ai_nodes.clear()
    return {"status": "success", "message": "Environment reset to baseline"}

# Serve frontend
html_path = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
os.makedirs(html_path, exist_ok=True)
app.mount("/", StaticFiles(directory=html_path, html=True), name="frontend")

if __name__ == "__main__":
    uvicorn.run("backend.api.main:app", host="0.0.0.0", port=5000, reload=True)


