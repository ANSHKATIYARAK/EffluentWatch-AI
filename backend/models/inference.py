"""
Model loading and inference.

Models are produced by `python -m experiments.soft_sensor.train_real` and must
exist before the API starts. There is deliberately no silent fallback formula:
if the models are missing, the API refuses to start, so a demo can never show
numbers that did not come from the trained models.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict

import joblib
import numpy as np

from backend.models.dataset import FEATURES

MODEL_DIR = Path(__file__).resolve().parent / "trained_models"
Z90 = 1.645


class ModelsMissing(RuntimeError):
    pass


@dataclass
class Estimate:
    value: float
    low: float   # 90% interval, from spread of the forest's trees
    high: float


@dataclass
class Inference:
    cod: Estimate
    bod: Estimate
    anomaly_score: float      # 0 = typical plant behaviour, 1 = highly unusual
    is_anomaly: bool


@lru_cache(maxsize=1)
def _models():
    paths = {n: MODEL_DIR / f for n, f in (
        ("cod", "rf_cod.joblib"), ("bod", "rf_bod.joblib"), ("iso", "iso_effluent.joblib"))}
    missing = [str(p) for p in paths.values() if not p.exists()]
    if missing:
        raise ModelsMissing(
            "Trained models not found: " + ", ".join(missing) +
            ". Run: python -m experiments.soft_sensor.train_real")
    return {n: joblib.load(p) for n, p in paths.items()}


@lru_cache(maxsize=1)
def model_card() -> Dict:
    p = MODEL_DIR / "model_card.json"
    return json.loads(p.read_text()) if p.exists() else {}


def ensure_loaded() -> None:
    _models()


def _estimate(model, x: np.ndarray) -> Estimate:
    per_tree = np.array([t.predict(x)[0] for t in model.estimators_])
    mu, sd = per_tree.mean(), per_tree.std()
    return Estimate(
        value=float(np.expm1(mu)),
        low=float(np.expm1(mu - Z90 * sd)),
        high=float(np.expm1(mu + Z90 * sd)),
    )


def _iso_transform(x: np.ndarray) -> np.ndarray:
    return np.log1p(np.abs(x)) * np.sign(x)


def infer(reading: Dict[str, float]) -> Inference:
    m = _models()
    x = np.array([[reading[f] for f in FEATURES]], dtype=float)
    xi = _iso_transform(x)
    # Below the threshold (set on training data, stored in the model card) = alarm.
    threshold = model_card().get("models", {}).get("anomaly", {}).get("alarm_threshold", 0.0)
    margin = float(m["iso"].decision_function(xi)[0]) - threshold
    anomaly_score = float(1.0 / (1.0 + np.exp(margin * 40.0)))  # 0.5 exactly at the threshold
    return Inference(
        cod=_estimate(m["cod"], x),
        bod=_estimate(m["bod"], x),
        anomaly_score=anomaly_score,
        is_anomaly=margin < 0,
    )
