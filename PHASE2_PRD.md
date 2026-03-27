# Phase-2 Productisation Plan & PRD 

## 1. High-Level Implementation Roadmap (Post-Hackathon)
*Target Timeline: 6–18 months*

### Phase 1 – Pilot in 1–2 Industrial Clusters (Months 0–3)
**Objectives:**
- Collect real sensor + lab data to train proper COD/BOD/TSS models.
- Validate end-to-end system in a controlled environment.

**Key tasks:**
- **Instrumentation & Data Contracts**: Install sensor nodes (pH, EC, Turbidity, DO, Temp, Flow) at 1-2 willing partner industries. Integrate with their existing lab workflow to record timestamped lab-measured COD, BOD, TSS, NH₃-N.
- **Data Lake & Pipeline**: Stand up PostgreSQL/Timescale. Build ETL scripts merging sensor stats (mean, min, max, gradients) with sparse lab results.
- **First Real ML Models**: Train baseline supervised predictive models (RF/XGBoost/GPR) and Isolation Forest anomaly models per site.
- **Integrate Models**: Transition FastAPI inference from the synthetic fallback to the newly trained `.pkl` models.

### Phase 2 – Multi-Site ML & Novelty (Months 3–9)
**Objectives:**
- Generalize the ML system. Add novelty via transfer learning, site adaptation, uncertainty, and drift handling.

**Key tasks:**
- **Multi-task Models**: Train a shared base (gradient boosting / NN) that predicts COD, BOD, and TSS jointly.
- **Site Adaptation / Transfer Learning**: Train a global base model, then fine-tune lightweight calibration layers per plant using only their last *N* lab samples (Few-Shot Adaptation).
- **Uncertainty Confidence Scoring**: Provide prediction intervals (e.g. 95% CI). Display confidently in UI: `"COD: 180 mg/L (± 20)"`. Use high uncertainty as a trigger for manual lab sampling.
- **Advanced Anomaly Detection**: Add an LSTM/autoencoder anomaly model on time-series sequences. Blend with Isolation Forest output.
- **Drift Detection**: Monitor input/output drift. Trigger automated retraining jobs when residuals drift past thresholds.

### Phase 3 – Scaling & Regulatory Integration (Months 9+)
**Objectives:**
- Deploy as a multi-tenant SaaS/on-prem product. Harden security, compliance, and access control.

**Key tasks:**
- **Multi-Tenant Backend**: Data segregation per regulator / cluster / client.
- **RBAC**: Segment roles (Regulator, Operator, Read-Only Analyst).
- **Compliance Exports**: Scheduled PDF/CSV data aligned with local effluent norms.
- **Deployment**: True containerization (Docker/K8s) with Blue/Green deployment topology.

---

## 2. Production-Grade PRD (Phase-2+ EffluentWatch)

### 2.1 Product Overview
EffluentWatch AI is a platform for continuous industrial effluent monitoring that uses low-cost sensors and AI to predict key pollution parameters (COD, BOD, TSS), detect anomalies and suspected illegal discharges in real time, and provide regulators and industries with an actionable risk view of outlets and sewer segments.

### 2.2 Goals and Non-Goals
**Goals**
- Ingest continuous sensor data from multiple industrial outlets at scale.
- Predict COD, BOD, and TSS in near real time (R² ≥ 0.8).
- Detect and prioritize illegal or abnormal discharges.
- Provide actionable explanations and histories for enforcement/optimization.
- Support secure, auditable pilot deployments with pollution control boards.

**Non-Goals (Phase-2)**
- Automatic physical actuation (e.g., auto-closing valves).
- Full sewer-network hydraulic modelling.
- Nationwide deployment (focusing on pilot clusters first).

### 2.3 Personas
- **Regulatory Officer**: Needs risk ranking, audit trails, and compliance reports.
- **Plant Manager / EHS**: Needs live status, early warnings, and audit evidence.
- **Field Inspector**: Needs a mobile interface pinpointing sewer locations and live anomalies.
- **ML Engineer**: Needs configuration pipelines to manage retraining, data slicing, and version rollouts.

### 2.4 Functional Requirements
- **Data Ingestion**: HTTP/MQTT schema validation. Store sensor streams and lab results.
- **ML Management**: API tooling to configure training jobs, track artifacts, and load versioned site-models.
- **Real-Time Digital Twin**: Continuous calculation of WQI, Isolation Forest anomalies, and multi-factor Risk score.
- **Events Engine**: Emits timestamped triggers transitioning between NORMAL, WARNING, and CRITICAL thresholds.
- **Reporting**: Monthly PDF/CSV auto-generation analyzing breach distributions.

### 2.5 Non-Functional Requirements
- **Scalability**: Handle hundreds of high-frequency data sinks.
- **Latency**: Sub-2-second inference turnaround.
- **Reliability**: Graceful handling of out-of-range sensor values (dropping back to subset risk computation).
- **Security**: Granular RBAC, TLS transit, and immutable audit logs.

### 2.6 Risks and Mitigations
- **Sparse/Biased Lab Data**: Mitigate using active learning (suggest exactly when to sample for max ML utility).
- **Sensor Drift/Fouling**: Mitigate using secondary sensor-health anomaly models and manual calibration logs.
- **Regulatory AI Skepticism**: Mitigate via relentless explainability (e.g., the AI Insights panel) and positioning as a decision-support copilot, not an absolute lab replacement.
