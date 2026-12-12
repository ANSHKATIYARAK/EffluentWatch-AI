# Methods

## Problem

COD and BOD are the main indicators regulators use for organic pollution in effluent, but both need laboratory analysis (BOD takes five days in its standard form, three days in the Indian variant). pH, conductivity and suspended solids can be measured continuously with inexpensive online sensors. EffluentWatch learns the relationship between the two, so a likely breach can be flagged between laboratory tests.

## Data

**UCI Water Treatment Plant** (Bejar, Cortes & Poch, 1993): daily records from an urban wastewater treatment plant near Barcelona, 1 Jan 1990 to 30 Oct 1991, 527 days. Samples were taken at three points: raw influent (E), input to the secondary settler (D) and final effluent (S). Each point has pH, conductivity (COND), suspended solids (SS), COD (DQO) and BOD (DBO).

We stack the three points into one table: one row per (day, point). Pooling the points gives the models a wide concentration range, from treated effluent (COD around 90 mg/L) to raw sewage (around 400 mg/L). Rows missing an input or the target are dropped; nothing is imputed.

## Split

The split is **chronological**: days before 24 Apr 1991 are for training (75%), and later days are for testing. There is no random shuffling, so nothing from the future reaches the model. The anomaly detector and its alarm threshold also use training days only.

## Soft-sensors (COD and BOD)

- **Inputs:** pH, conductivity (µS/cm), suspended solids (mg/L).
- **Model:** Random Forest regression with 300 trees and min_samples_leaf=3, fitted on log(1+y) to handle the skewed concentration distribution.
- **Uncertainty:** mean ± 1.645 × the standard deviation of the per-tree predictions (in log space), reported as a "90% range". On held-out data this range covers the lab value 78% of the time. It is therefore narrower than a calibrated 90% interval, and the dashboard presents it as indicative.

| Held-out (Apr–Oct 1991) | COD | BOD |
|---|---|---|
| R² | 0.79 | 0.80 |
| Mean absolute error | 45.3 mg/L | 20.1 mg/L |
| Naive baseline (training median) error | 123.0 mg/L | 58.4 mg/L |
| Breach precision / recall vs CPCB limit | 0.89 / 0.84 (limit 250) | 1.00 / 0.97 (limit 30) |

Suspended solids carry most of the COD signal (91% of feature importance), followed by conductivity (7%) and pH (2%).

## Unusual-discharge detection

- **Model:** Isolation Forest (300 trees) on sign(x)·log(1+|x|) of the three sensor readings from training days.
- **Alarm threshold:** the 0.5th percentile of training scores, so about 1 alarm per 200 normal readings is accepted by design. This is chosen without test data.
- **False alarms on real held-out readings:** 0.3%.
- **Detection:** public data contains no labelled illegal discharges. We inject a synthetic signature into each real held-out reading and measure how many are caught. The signature is a pH shift of 1.5–3 units, conductivity raised by 1,500–4,000 µS/cm, and suspended solids multiplied by 3–8. Detected: 100%. This shows the detector reacts to that signature. It does not prove performance on real discharges, which needs field data.

## Decision logic

For each reading, `backend/digital_twin/engine.py` assigns:

- **CRITICAL** when any of these holds:
  - the lower end of the COD or BOD range is above the limit;
  - pH is outside 5.5–9.0;
  - suspended solids are above twice the limit;
  - the anomaly score is above 0.8.
- **WARNING** when any of these holds:
  - the COD or BOD estimate, or the upper end of its range, is above the limit;
  - suspended solids are above the limit;
  - an anomaly is flagged;
  - COD jumps more than 3 standard deviations from the outlet's recent readings.
- **NORMAL** otherwise.

Every status comes with the specific reasons that triggered it.

Limits default to CPCB General Standards for discharge into inland surface water (COD 250, BOD 30, TSS 100 mg/L, pH 5.5–9.0) and can be configured per deployment.

## Reproduce

```bash
python -m experiments.soft_sensor.train_real
```

This rewrites the three models and `model_card.json`. The seed is fixed (42), so results are deterministic for a given scikit-learn version.

## Limitations and next steps

1. **Domain shift:** the models are trained on one municipal plant, not on Indian industrial effluent. A pilot should collect paired online-sensor and laboratory readings at target outlets (for example, a CETP) and retrain with the same script.
2. **Interval calibration:** conformal prediction on a calibration split would give ranges with guaranteed coverage.
3. **Real discharge labels:** TNPCB inspection records of confirmed violations would allow detection to be measured directly.
4. **Sensor faults:** a fouled or drifting sensor can look like a discharge. Production use should add sensor-health checks such as flat-lines, out-of-range values and drift against periodic lab samples.
