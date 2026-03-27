from dataclasses import dataclass
from typing import Dict, Optional
import math
import numpy as np
from collections import deque

@dataclass
class EffluentSample:
    timestamp: float   # unix ms
    ph: float
    ec_uScm: float
    turbidity_ntu: float
    do_mgL: float
    temp_c: float
    flow_m3_per_h: float
    bod_mgL: Optional[float] = None  # lab values, if available
    cod_mgL: Optional[float] = None
    tss_mgL: Optional[float] = None
    nh3N_mgL: Optional[float] = None

def tds_from_ec(ec_uScm: float, ke: float = 0.7) -> float:
    """TDS (mg/L) from EC (µS/cm) via linear relation."""
    return ke * ec_uScm

def pollutant_load_kg_per_day(flow_m3_per_h: float, conc_mgL: float) -> float:
    """Load = Q * C, with unit conversion."""
    return flow_m3_per_h * 24.0 * conc_mgL * 1e-3

def bod_first_order(L0: float, k_day: float, t_days: float) -> float:
    """BOD exerted at time t: BOD_t = L0 * (1 - exp(-k t))."""
    return L0 * (1.0 - math.exp(-k_day * t_days))

def normalized_exceedance(value: float, limit: float) -> float:
    if limit <= 0:
        return 0.0
    return value / limit

# DOE-style WQI computation (simplified)
def si_do(do_percent: float) -> float:
    x = max(0.0, min(200.0, do_percent))
    return max(0.0, min(100.0, -0.395 + 0.030 * x**2 - 0.00020 * x**3))

def si_bod(bod: float) -> float:
    if bod <= 0: return 30.0
    if bod >= 12: return 0.0
    return 30.0 * (1 - bod / 12.0)

def si_cod(cod: float) -> float:
    if cod <= 20: return 100.0
    if cod >= 150: return 0.0
    return 100.0 * (1 - (cod - 20) / (150 - 20))

def si_an(nh3N: float) -> float:
    if nh3N <= 0.1: return 100.0
    if nh3N >= 2.7: return 0.0
    return 100.0 * (1 - (nh3N - 0.1) / (2.7 - 0.1))

def si_ss(tss: float) -> float:
    if tss <= 25: return 100.0
    if tss >= 300: return 0.0
    return 100.0 * (1 - (tss - 25) / (300 - 25))

def si_ph(ph: float) -> float:
    if ph < 5 or ph > 9: return 0.0
    return 100.0 - abs(ph - 7.0) * 25.0

def wqi_doe_style(sample: EffluentSample) -> Optional[float]:
    if sample.bod_mgL is None or sample.cod_mgL is None \
       or sample.tss_mgL is None or sample.nh3N_mgL is None:
        return None

    do_percent = min(200.0, max(0.0, (sample.do_mgL / 8.0) * 100.0))

    SIDO  = si_do(do_percent)
    SIBOD = si_bod(sample.bod_mgL)
    SICOD = si_cod(sample.cod_mgL)
    SIAN  = si_an(sample.nh3N_mgL)
    SISS  = si_ss(sample.tss_mgL)
    SIpH  = si_ph(sample.ph)

    return (0.22 * SIDO + 0.19 * SIBOD + 0.16 * SICOD +
            0.15 * SIAN + 0.16 * SISS + 0.12 * SIpH)

class RollingStats:
    def __init__(self, window: int = 60):
        self.window = window
        self.values = deque(maxlen=window)

    def update(self, x: float) -> Dict[str, float]:
        self.values.append(x)
        arr = np.array(self.values, dtype=float)
        mu = arr.mean()
        sigma = arr.std(ddof=1) if len(arr) > 1 else 0.0
        z = 0.0 if sigma == 0 else (x - mu) / sigma
        return {"mean": mu, "std": sigma, "z": z}

def effluent_risk(sample: EffluentSample,
                  limits: Dict[str, float],
                  anomaly_score: float,
                  wqi: Optional[float]) -> float:
    ex_cod = normalized_exceedance(sample.cod_mgL or 0, limits.get("cod", 1.0))
    ex_bod = normalized_exceedance(sample.bod_mgL or 0, limits.get("bod", 1.0))
    ex_tss = normalized_exceedance(sample.tss_mgL or 0, limits.get("tss", 1.0))

    max_ex = max(ex_cod, ex_bod, ex_tss)

    w1, w2, w3 = 0.5, 0.3, 0.2
    wqi_term = 0.0 if wqi is None else (1.0 - min(max(wqi, 0), 100) / 100.0)

    raw = w1 * max_ex + w2 * anomaly_score + w3 * wqi_term
    return float(max(0.0, min(1.0, raw)))
