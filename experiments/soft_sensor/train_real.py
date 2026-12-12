"""
Train and evaluate the EffluentWatch soft-sensors on REAL plant data.

    python -m experiments.soft_sensor.train_real

What it does
------------
1. Loads the UCI Water Treatment Plant dataset (527 real days, 3 sampling points).
2. Splits CHRONOLOGICALLY: the first 75% of days train the models, the last
   25% are held out. No random shuffling, so there is no leakage from the future.
3. Trains Random Forest soft-sensors that estimate lab COD and BOD from three
   low-cost online sensors: pH, conductivity and suspended solids.
4. Trains an Isolation Forest on normal plant behaviour (training days only).
5. Reports, on the held-out days only:
     - COD/BOD regression error vs a naive baseline
     - how often the model correctly flags a CPCB discharge-limit breach
     - prediction-interval coverage
     - anomaly-detector false-alarm rate on real days, and detection rate on
       synthetic discharge events injected into real days (clearly labelled)
6. Writes the models and a model_card.json that the dashboard displays as-is.
"""
from __future__ import annotations

import json
import platform
import random
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score

from backend.core.limits import CPCB_LIMITS
from backend.models.dataset import FEATURE_LABELS, FEATURES, STAGES, load_records

OUT_DIR = Path(__file__).resolve().parents[2] / "backend" / "models" / "trained_models"
SEED = 42
TRAIN_FRACTION = 0.75
N_TREES = 300
ISO_CONTAMINATION = 0.03
# Alarm threshold: the 0.5th percentile of the detector's score on TRAINING data,
# i.e. we accept ~1 alarm in 200 normal readings. Chosen without looking at test data.
ALARM_PERCENTILE = 0.5


def inject_discharge(x: np.ndarray, rng: random.Random) -> np.ndarray:
    """A synthetic illegal-discharge event: concentrated, high-solids, high-salt waste,
    often with a pH shock. Applied to a REAL reading. Used only for evaluation."""
    ph, ec, tss = x
    ph = ph + rng.choice([-1, 1]) * rng.uniform(1.5, 3.0)
    ec = ec + rng.uniform(1500, 4000)
    tss = tss * rng.uniform(3.0, 8.0)
    return np.array([min(max(ph, 1.0), 13.5), ec, tss])


def interval(model: RandomForestRegressor, X: np.ndarray, z: float = 1.645):
    """Mean and 90% interval from the spread of the individual trees (log space)."""
    per_tree = np.stack([t.predict(X) for t in model.estimators_])
    mu, sd = per_tree.mean(0), per_tree.std(0)
    return np.expm1(mu), np.expm1(mu - z * sd), np.expm1(mu + z * sd)


def train_target(records, target, split_day):
    rows = [r for r in records if r.complete(target)]
    X = np.array([r.features() for r in rows])
    y = np.array([getattr(r, target) for r in rows])
    tr = np.array([r.day < split_day for r in rows])
    te = ~tr

    model = RandomForestRegressor(
        n_estimators=N_TREES, min_samples_leaf=3, random_state=SEED, n_jobs=2
    ).fit(X[tr], np.log1p(y[tr]))

    pred, lo, hi = interval(model, X[te])
    naive = np.full(te.sum(), np.median(y[tr]))
    limit = CPCB_LIMITS[target.split("_")[0]]
    true_breach, pred_breach = y[te] > limit, pred > limit
    tp = int((true_breach & pred_breach).sum())
    fp = int((~true_breach & pred_breach).sum())
    fn = int((true_breach & ~pred_breach).sum())
    tn = int((~true_breach & ~pred_breach).sum())

    per_stage = {}
    stages_te = np.array([r.stage for r in rows])[te]
    for st in STAGES:
        m = stages_te == st
        if m.sum():
            per_stage[st] = {
                "n": int(m.sum()),
                "mae": round(float(mean_absolute_error(y[te][m], pred[m])), 1),
                "lab_mean": round(float(y[te][m].mean()), 1),
            }

    metrics = {
        "n_train": int(tr.sum()),
        "n_test": int(te.sum()),
        "r2": round(float(r2_score(y[te], pred)), 3),
        "mae_mgL": round(float(mean_absolute_error(y[te], pred)), 1),
        "naive_mae_mgL": round(float(mean_absolute_error(y[te], naive)), 1),
        "interval90_coverage": round(float(((y[te] >= lo) & (y[te] <= hi)).mean()), 3),
        "limit_mgL": limit,
        "breach_detection": {
            "precision": round(tp / max(1, tp + fp), 3),
            "recall": round(tp / max(1, tp + fn), 3),
            "accuracy": round((tp + tn) / max(1, len(pred)), 3),
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        },
        "per_stage": per_stage,
        "feature_importance": {
            f: round(float(i), 3) for f, i in zip(FEATURES, model.feature_importances_)
        },
    }
    return model, metrics


def main():
    records = load_records()
    days = sorted({r.day for r in records})
    split_day = days[int(len(days) * TRAIN_FRACTION)]
    print(f"{len(days)} days, {days[0]} .. {days[-1]}; held-out from {split_day}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    card = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": {
            "name": "UCI Water Treatment Plant (Bejar, Cortes & Poch, 1993)",
            "url": "https://archive.ics.uci.edu/dataset/106/water+treatment+plant",
            "description": "Daily lab measurements from an urban wastewater plant, Barcelona",
            "first_day": str(days[0]),
            "last_day": str(days[-1]),
            "n_days": len(days),
            "sampling_points": STAGES,
        },
        "split": {
            "method": "chronological",
            "train": f"{days[0]} to day before {split_day}",
            "test": f"{split_day} to {days[-1]}",
            "split_day": str(split_day),
        },
        "features": {f: FEATURE_LABELS[f] for f in FEATURES},
        "limits": CPCB_LIMITS,
        "environment": {"python": platform.python_version(), "sklearn": sklearn.__version__},
        "models": {},
    }

    for target, fname in (("cod_mgL", "rf_cod.joblib"), ("bod_mgL", "rf_bod.joblib")):
        model, m = train_target(records, target, split_day)
        joblib.dump(model, OUT_DIR / fname, compress=3)
        card["models"][target.split("_")[0]] = {"type": "RandomForestRegressor (log target)", **m}
        print(f"{target}: R2={m['r2']} MAE={m['mae_mgL']} (naive {m['naive_mae_mgL']}) "
              f"breach P/R={m['breach_detection']['precision']}/{m['breach_detection']['recall']} "
              f"cov90={m['interval90_coverage']}")

    # ---- Anomaly detector -------------------------------------------------
    usable = [r for r in records if all(v is not None for v in r.features())]
    Xtr = np.array([r.features() for r in usable if r.day < split_day])
    Xte = np.array([r.features() for r in usable if r.day >= split_day])
    iso = IsolationForest(n_estimators=300, contamination=ISO_CONTAMINATION, random_state=SEED)
    iso.fit(np.log1p(np.abs(Xtr)) * np.sign(Xtr))
    joblib.dump(iso, OUT_DIR / "iso_effluent.joblib", compress=3)

    def decision(X):
        return iso.decision_function(np.log1p(np.abs(X)) * np.sign(X))

    threshold = float(np.percentile(decision(Xtr), ALARM_PERCENTILE))

    def flags(X):
        return decision(X) < threshold

    rng = random.Random(SEED)
    injected = np.array([inject_discharge(x, rng) for x in Xte])
    false_alarm = float(flags(Xte).mean())
    detection = float(flags(injected).mean())
    card["models"]["anomaly"] = {
        "type": "IsolationForest",
        "contamination": ISO_CONTAMINATION,
        "alarm_threshold": round(threshold, 5),
        "alarm_threshold_rule": f"{ALARM_PERCENTILE}th percentile of training scores",
        "n_train": int(len(Xtr)),
        "n_test_real": int(len(Xte)),
        "false_alarm_rate_real_days": round(false_alarm, 3),
        "detection_rate_injected_events": round(detection, 3),
        "note": ("No labelled illegal-discharge events exist in public data. Detection rate is "
                 "measured on synthetic discharge signatures (pH shock, +1500-4000 uS/cm, "
                 "3-8x solids) injected into real held-out readings."),
    }
    print(f"anomaly: false alarms on real days={false_alarm:.3f}, "
          f"detected injected events={detection:.3f}")

    (OUT_DIR / "model_card.json").write_text(json.dumps(card, indent=2))
    print(f"wrote models and model_card.json to {OUT_DIR}")


if __name__ == "__main__":
    main()
