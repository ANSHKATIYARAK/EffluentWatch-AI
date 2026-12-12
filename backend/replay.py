"""
Replays REAL held-out plant data as if it were arriving from field sensors.

Each outlet streams one sampling point of the UCI plant, day by day, starting
at the first held-out day (never seen in training). The lab COD/BOD for that
day travels with the reading as ground truth, so the dashboard can show the
AI estimate next to what the lab actually measured. The lab values are never
given to the model.
"""
from __future__ import annotations

import random
from typing import Dict, Iterator, List, Optional

from backend.models.dataset import load_records
from backend.models.inference import model_card

# stage = plant sampling point replayed; offset = start this many records into
# the held-out period, so two outlets on the same stage show different days.
OUTLETS = {
    "OUTLET_A": {"stage": "S", "offset": 0, "name": "Outlet A", "desc": "Treated effluent"},
    "OUTLET_B": {"stage": "S", "offset": 60, "name": "Outlet B", "desc": "Treated effluent"},
    "OUTLET_C": {"stage": "D", "offset": 20, "name": "Outlet C", "desc": "Partially treated effluent"},
}


def _heldout_series(stage: str) -> List[dict]:
    split = model_card().get("split", {}).get("split_day")
    out = []
    for r in load_records(stages=stage):
        if split and str(r.day) < split:
            continue
        if any(v is None for v in (r.ph, r.ec_uScm, r.tss_mgL)):
            continue
        out.append({
            "ph": r.ph, "ec_uScm": r.ec_uScm, "tss_mgL": r.tss_mgL,
            "flow_m3_per_day": r.flow_m3_per_day,
            "lab_cod_mgL": r.cod_mgL, "lab_bod_mgL": r.bod_mgL,
            "source_day": str(r.day),
        })
    return out


def inject_discharge(reading: dict, rng: random.Random) -> dict:
    """Same synthetic discharge signature used to evaluate the anomaly detector."""
    r = dict(reading)
    r["ph"] = min(max(r["ph"] + rng.choice([-1, 1]) * rng.uniform(1.5, 3.0), 1.0), 13.5)
    r["ec_uScm"] = r["ec_uScm"] + rng.uniform(1500, 4000)
    r["tss_mgL"] = r["tss_mgL"] * rng.uniform(3.0, 8.0)
    r["lab_cod_mgL"] = None  # no lab truth exists for a simulated event
    r["lab_bod_mgL"] = None
    r["injected"] = True
    return r


class ReplayFeed:
    def __init__(self, seed: int = 7):
        self.series: Dict[str, List[dict]] = {o: _heldout_series(m["stage"]) for o, m in OUTLETS.items()}
        self.pos: Dict[str, int] = {o: m["offset"] for o, m in OUTLETS.items()}
        self.pending_injections: Dict[str, int] = {}
        self.rng = random.Random(seed)

    def reset(self) -> None:
        self.pos = {o: m["offset"] for o, m in OUTLETS.items()}
        self.pending_injections.clear()

    def schedule_injection(self, outlet_id: str, readings: int = 4) -> bool:
        if outlet_id not in OUTLETS:
            return False
        self.pending_injections[outlet_id] = readings
        return True

    def next(self) -> Iterator[tuple]:
        for outlet_id, series in self.series.items():
            if not series:
                continue
            i = self.pos[outlet_id] % len(series)
            self.pos[outlet_id] += 1
            reading = dict(series[i], injected=False)
            left: Optional[int] = self.pending_injections.get(outlet_id)
            if left:
                reading = inject_discharge(reading, self.rng)
                self.pending_injections[outlet_id] = left - 1
            yield outlet_id, reading
