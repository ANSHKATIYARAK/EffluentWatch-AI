# EffluentWatch AI

**Continuous effluent compliance monitoring for pollution control boards.**

Industrial wastewater is checked by laboratory tests for COD and BOD that take days and happen only occasionally. Between tests, an outlet can discharge above its consent limits without anyone knowing. EffluentWatch estimates COD and BOD every few seconds from three low-cost online sensors (pH, conductivity and suspended solids). It flags likely limit breaches and unusual discharge patterns, so inspectors know **which outlet to sample, and when**.

It supports certified laboratory testing; it does not replace it.

![Dashboard](docs/dashboard.png)

## Results on real data

The models are trained and tested on the **UCI Water Treatment Plant** dataset: 527 days of real lab measurements from a municipal wastewater plant. The data is split **chronologically**: the models learn from 1990-01-01 to 1991-04-23 and are tested only on 1991-04-24 to 1991-10-30, which they never saw.

| Target | R² | Mean abs. error | Naive baseline error | Breach precision | Breach recall |
|---|---|---|---|---|---|
| COD (limit 250 mg/L) | 0.79 | 45 mg/L | 123 mg/L | 89% | 84% |
| BOD (limit 30 mg/L) | 0.80 | 20 mg/L | 58 mg/L | 100% | 97% |

*Breach precision/recall*: how often the model, from the three sensors alone, correctly says the lab result will exceed the CPCB limit.

**Unusual-discharge detector** (Isolation Forest): false alarms on **0.3%** of real held-out readings, and **100%** of simulated discharge events detected. Public data contains no labelled illegal-discharge events, so detection is measured on synthetic discharge signatures injected into real readings. This is stated wherever the number appears.

All figures are produced by [`experiments/soft_sensor/train_real.py`](experiments/soft_sensor/train_real.py) and written to [`model_card.json`](backend/models/trained_models/model_card.json). The dashboard's *Model & validation* tab displays that file directly. Method details and limitations are in [METHODS.md](METHODS.md).

## Run it

**Windows:** double-click `run.bat`, or run it from a terminal.
**Linux / macOS:** `./run.sh`

On first run the script creates a virtual environment, installs dependencies and, if needed, trains the models (about a minute). It then opens **http://127.0.0.1:5000**.

**Docker:**

```bash
docker build -t effluentwatch .
docker run -p 5000:5000 effluentwatch
```

Requires Python 3.11 or newer.

## What you see

- **Three outlets** replaying real, held-out plant records, one day every two seconds: two treated-effluent streams and one partially treated stream. A banner states that the data is a replay, not a live feed.
- For each outlet, the **AI estimate of COD and BOD with a 90% range**, the **lab value actually measured that day** (never given to the model), the measured sensors, and **plain-language reasons** for the status.
- **COD chart**: AI estimate, uncertainty band, lab measurements and the permitted limit.
- **Alert log** of every status change.
- **Compliance log export (CSV)**: every reading, estimate, range, lab value, decision and reason.
- **Demonstration controls**: overlay a *simulated* discharge on one outlet. Simulated readings are labelled "SIMULATED EVENT" and have no lab value.

## Connecting real sensors

Field devices send readings to `POST /ingest`:

```json
{ "outlet_id": "SIPCOT_RANIPET_07", "ph": 7.4, "ec_uScm": 1850, "tss_mgL": 42 }
```

Set `EW_INGEST_TOKEN` and send it as the `X-Ingest-Token` header. Set `EW_REPLAY=false` to switch off the replay. Limits can be changed per deployment (for example, to match TNPCB consent conditions) with `EW_COD_LIMIT`, `EW_BOD_LIMIT`, `EW_TSS_LIMIT`, `EW_PH_MIN` and `EW_PH_MAX`. See [.env.example](.env.example).

API documentation is served at **http://127.0.0.1:5000/docs**.

## Project layout

```
backend/
  api/main.py              FastAPI app: ingestion, status, events, CSV export, replay
  digital_twin/engine.py   per-outlet risk assessment and reasons
  models/dataset.py        UCI dataset loader
  models/inference.py      model loading and inference (fails loudly if models are missing)
  models/trained_models/   trained models + model_card.json
  replay.py                replays held-out real data; demo discharge overlay
  core/limits.py           CPCB discharge limits
experiments/soft_sensor/train_real.py   training and evaluation
frontend/                  dashboard (HTML, CSS, JS; Chart.js)
data/uci_wtp/              UCI Water Treatment Plant dataset (CC BY 4.0)
tests/                     API and replay tests
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Limitations

- The models are trained on **one municipal plant in Spain (1990–91)**. Industrial effluent in Tamil Nadu (textiles, tanneries, chemicals) has different chemistry. Before deployment, recalibrate the models on paired sensor and lab readings from the target sites; the training script works unchanged on such data.
- The 90% ranges cover the lab value 78% of the time on held-out data. Treat them as indicative.
- Without labelled real discharge events, detection performance is measured on simulated events.

## Data

Bejar, J., Cortes, U. & Poch, M. (1993). *Water Treatment Plant* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5FS4C (CC BY 4.0)
