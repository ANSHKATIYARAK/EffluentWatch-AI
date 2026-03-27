# EffluentWatch AI Monitoring Engine 💧🧠

**EffluentWatch** is an **AI decision system for environmental risk detection**. 

*“Our system uses AI to learn the relationship between cheap sensor data and critical pollution indicators like COD and BOD. We also use anomaly detection models to identify patterns that indicate illegal discharge. This allows us to detect pollution events in real time, instead of waiting days for lab results.”*


This system provides a "Mission Control" visual dashboard equipped with anomaly detection (Isolation Forests) to easily spot illegal industrial discharge and structural faults instantly.

## 🔬 Model Card & Methodology

> **IMPORTANT: "Lab-in-the-Loop" Design**
> This AI is NOT designed to replace certified laboratory testing or evade environmental boards. Instead, it serves as a continuous early-warning prioritization layer. Because laboratories take ~3-4 days to return COD/BOD reports, malicious industrial dumping goes undetected. EffluentWatch solves this by providing micro-second risk analysis to trigger an immediate physical lab sample when anomalies occur.

### Technical Model Details
- **Architecture**: Ensembled Random Forest Regressors (for COD/BOD soft-sensing) fused with Isolation Forests (for structural discharge anomaly detection).
- **Core Inputs**: Windowed aggregation of Edge-Level pH, Electrical Conductivity (EC), Turbidity (NTU), Temperature, and DO.
- **Standards Alignment**: System computes internal limits mapping exactly to the Malaysian Department of Environment (DOE) Quality Index and the standard Environmental Protection Act schedules for COD/BOD thresholds.
- **Uncertainty Scaling**: Emits mathematically bounded ± Confidence Intervals on all output predictions to keep regulator expectations precise. Predictions are capped automatically if readings drift heavily (e.g. >2000 mg/L).

## 🚀 How to Run (1-Click Start)

Make sure you have a python virtual environment set up with dependencies installed. 
On Windows, you can start the entire stack instantly:

```bash
run_all.bat
```

This will automatically spawn:
1. The **FastAPI Backend Server** (hosts API + Digital Twin + Frontend files)
2. The **IoT Simulator** (streams emulated sensor data)

Open your browser to: **http://localhost:5000**

## 🏗️ Architecture

1. **IoT Sensors** → Measure `pH`, `EC`, `Turbidity`, `Temp`, `DO`, `Flow`. (Simulated locally for demo).
2. **FastAPI Ingestion** → Robust JSON validation (Pydantic) API.
3. **Digital Twin & AI Inference** → Computes the `Water Quality Index (WQI)`, predicts `COD/BOD` using local proxy-models, and assesses an Isolation Forest anomaly score.
4. **Web Dashboard** → A sharp `#0B0F14` dark-mode UI with React + Tailwind + Chart.js outlining real-time events, timelines, and alert parameters without lag.

## ⚡ Demo Usage
To prove the capability of the AI in front of Judges:
- Allow the simulation to reach steady state.
- Focus on the single live graph plotting the predicted Chemical Oxygen Demand (COD).
- Click the red **Trigger Spike** button in the dashboard.
- Watch as the system immediately classifies a CRITICAL illegal discharge due to a detected structural artifact from localized conductivity & turbidity spikes.
