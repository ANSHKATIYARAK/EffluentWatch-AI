# EffluentWatch AI - Implementation Checklist

Based on the mapping to the IHDT project:

- [x] **1. Overall System Architecture (Service Orchestration)**
  - [x] Copy and adapt `docker-compose.yml` (MQTT, Redis, Backend, Simulator).
  - [x] Copy and adapt `main.py` to orchestrate EffluentWatch (MQTT ingestion, ML engine).
- [ ] **2. Data Simulation & ML Pipeline**
  - [ ] Adapt `test_full_pipeline.py` into a robust ML test pipeline.
  - [ ] Adapt simulator into `effluent_sensor_simulator.py` (pH, turbidity, TDS, COD/BOD).
  - [ ] Adapt dataset builder and LSTM/RF train scripts.
  - [ ] Implement robustness tests: Noise robustness, Long-horizon, Label shuffle.
- [ ] **3. Digital Twin & Risk Scoring**
  - [ ] Adapt `debug_twin.py` to create `NodeDigitalTwin.update(sensor_payload)`.
  - [ ] Implement `get_risk_summary()` showing Bayesian risk (Normal/Warning/Critical), `primary_driver`, and explanation text.
- [ ] **4. Ingestion, Logging, Observability**
  - [ ] Reuse structured JSON logging for events (hypothesis, anomalies).
  - [ ] Set up health checks and endpoints (`/api/system/health`).
- [ ] **5. Edge Diagnostics & Camera**
  - [ ] Adapt `camera_test.py` for possible camera diagnostics (FPS, status logs).
- [ ] **6. AI Components & Checks**
  - [ ] Adapt `test_ai.py` into tests for the effluent ML stack smoke checks.
