#!/usr/bin/env bash
# EffluentWatch AI - one-command start (Linux/macOS). Creates .venv on first run.
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip >/dev/null
  .venv/bin/pip install -r requirements.txt
fi
if [ ! -f backend/models/trained_models/rf_cod.joblib ]; then
  .venv/bin/python -m experiments.soft_sensor.train_real
fi
echo "EffluentWatch AI at http://127.0.0.1:5000 (Ctrl+C to stop)"
exec .venv/bin/python -m backend.api.main
