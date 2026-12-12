"""
Per-outlet monitoring engine: turns one sensor reading into a risk assessment
with plain-language reasons an inspector can act on.
"""
from __future__ import annotations

from collections import deque
from typing import Any, Dict, List

import numpy as np

from backend.models.inference import infer


class OutletAIEngine:
    def __init__(self, outlet_id: str, limits: Dict[str, float], window: int = 30):
        self.outlet_id = outlet_id
        self.limits = limits
        self.cod_history: deque = deque(maxlen=window)

    def _cod_z(self, cod: float) -> float:
        if len(self.cod_history) < 5:
            return 0.0
        arr = np.array(self.cod_history)
        sd = arr.std(ddof=1)
        return 0.0 if sd == 0 else float((cod - arr.mean()) / sd)

    def update(self, reading: Dict[str, Any]) -> Dict[str, Any]:
        res = infer(reading)
        lim = self.limits
        z = self._cod_z(res.cod.value)
        self.cod_history.append(res.cod.value)

        reasons: List[str] = []
        level = "NORMAL"

        def raise_to(new):
            nonlocal level
            order = ["NORMAL", "WARNING", "CRITICAL"]
            if order.index(new) > order.index(level):
                level = new

        for name, est in (("COD", res.cod), ("BOD", res.bod)):
            limit = lim[name.lower()]
            rng = f"90% range {est.low:.0f}-{est.high:.0f}"
            if est.low > limit:
                raise_to("CRITICAL")
                reasons.append(f"Estimated {name} {est.value:.0f} mg/L ({rng}) is above the "
                               f"{limit:.0f} mg/L limit with high confidence")
            elif est.value > limit:
                raise_to("WARNING")
                reasons.append(f"Estimated {name} {est.value:.0f} mg/L ({rng}) is likely above "
                               f"the {limit:.0f} mg/L limit")
            elif est.high > limit:
                raise_to("WARNING")
                reasons.append(f"{name} {est.value:.0f} mg/L is within limit, but the upper "
                               f"estimate ({est.high:.0f}) crosses {limit:.0f} mg/L")

        tss = reading["tss_mgL"]
        if tss > lim["tss"]:
            raise_to("CRITICAL" if tss > 2 * lim["tss"] else "WARNING")
            reasons.append(f"Measured suspended solids {tss:.0f} mg/L exceed the "
                           f"{lim['tss']:.0f} mg/L limit")

        ph = reading["ph"]
        if not (lim["ph_min"] <= ph <= lim["ph_max"]):
            raise_to("CRITICAL")
            reasons.append(f"Measured pH {ph:.1f} is outside the permitted "
                           f"{lim['ph_min']}-{lim['ph_max']} range")

        if res.is_anomaly:
            raise_to("CRITICAL" if res.anomaly_score > 0.8 else "WARNING")
            reasons.append("Sensor pattern is unlike normal plant behaviour seen in training "
                           f"(anomaly score {res.anomaly_score:.2f}): possible unauthorised discharge")

        if abs(z) > 3:
            raise_to("WARNING")
            reasons.append(f"Sudden COD change: {z:+.1f} standard deviations from this outlet's "
                           "recent readings")

        ex = max(res.cod.value / lim["cod"], res.bod.value / lim["bod"], tss / lim["tss"])
        risk = float(min(1.0, 0.6 * min(ex, 1.5) / 1.5 + 0.4 * res.anomaly_score))
        if level == "CRITICAL":
            risk = max(risk, 0.7)
        elif level == "WARNING":
            risk = max(risk, 0.4)
        else:
            risk = min(risk, 0.39)

        return {
            "outlet_id": self.outlet_id,
            "risk_level": level,
            "risk_score": round(risk, 3),
            "cod_pred": round(res.cod.value, 1),
            "cod_low": round(res.cod.low, 1),
            "cod_high": round(res.cod.high, 1),
            "bod_pred": round(res.bod.value, 1),
            "bod_low": round(res.bod.low, 1),
            "bod_high": round(res.bod.high, 1),
            "anomaly_score": round(res.anomaly_score, 3),
            "is_anomaly": res.is_anomaly,
            "cod_z": round(z, 2),
            "reasons": reasons or ["All estimated and measured parameters within permitted limits"],
        }
