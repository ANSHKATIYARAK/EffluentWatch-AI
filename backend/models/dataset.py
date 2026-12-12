"""
Loader for the UCI "Water Treatment Plant" dataset (Bejar, Cortes & Poch, 1993).

Real daily lab measurements from an urban wastewater treatment plant near
Barcelona, Jan 1990 - Oct 1991 (527 days). Each day has readings at three
points of the plant:

    E = raw influent (untreated)
    D = input to secondary settler (partially treated)
    S = final effluent (treated)

For each point we use the parameters that can be measured with low-cost
online sensors (pH, conductivity, suspended solids) and the lab-measured
targets COD (DQO in Spanish) and BOD (DBO).

Source: https://archive.ics.uci.edu/dataset/106/water+treatment+plant
License: CC BY 4.0
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "uci_wtp" / "water-treatment.data"

COLUMNS = (
    "Q-E ZN-E PH-E DBO-E DQO-E SS-E SSV-E SED-E COND-E "
    "PH-P DBO-P SS-P SSV-P SED-P COND-P "
    "PH-D DBO-D DQO-D SS-D SSV-D SED-D COND-D "
    "PH-S DBO-S DQO-S SS-S SSV-S SED-S COND-S"
).split()

STAGES = {
    "E": "Raw influent (untreated)",
    "D": "Secondary settler input (partially treated)",
    "S": "Final treated effluent",
}

# Model inputs, in this exact order everywhere (training, inference, API).
FEATURES = ("ph", "ec_uScm", "tss_mgL")
FEATURE_LABELS = {
    "ph": "pH",
    "ec_uScm": "Conductivity (uS/cm)",
    "tss_mgL": "Total suspended solids (mg/L)",
}


@dataclass
class Record:
    day: date
    stage: str
    flow_m3_per_day: Optional[float]
    ph: Optional[float]
    ec_uScm: Optional[float]
    tss_mgL: Optional[float]
    cod_mgL: Optional[float]
    bod_mgL: Optional[float]

    def features(self) -> List[float]:
        return [getattr(self, f) for f in FEATURES]

    def complete(self, target: str) -> bool:
        vals = self.features() + [getattr(self, target)]
        return all(v is not None and not math.isnan(v) for v in vals)


def _num(x: str) -> Optional[float]:
    x = x.strip()
    return None if x in ("", "?") else float(x)


def load_days(path: Path = DATA_FILE) -> List[Dict]:
    """Return one dict per day, sorted by date: {'day': date, 'values': {column: float|None}}."""
    days = []
    with open(path, newline="") as fh:
        for row in csv.reader(fh):
            if not row:
                continue
            d, *vals = row
            dd, mm, yy = d[2:].split("/")  # "D-1/3/90" -> day/month/year
            days.append({
                "day": date(1900 + int(yy), int(mm), int(dd)),
                "values": {c: _num(v) for c, v in zip(COLUMNS, vals)},
            })
    days.sort(key=lambda r: r["day"])
    return days


def load_records(path: Path = DATA_FILE, stages: str = "EDS") -> List[Record]:
    """Flatten the plant data into one record per (day, sampling point)."""
    out = []
    for d in load_days(path):
        v = d["values"]
        for st in stages:
            out.append(Record(
                day=d["day"],
                stage=st,
                flow_m3_per_day=v["Q-E"],
                ph=v[f"PH-{st}"],
                ec_uScm=v[f"COND-{st}"],
                tss_mgL=v[f"SS-{st}"],
                cod_mgL=v[f"DQO-{st}"],
                bod_mgL=v[f"DBO-{st}"],
            ))
    return out
