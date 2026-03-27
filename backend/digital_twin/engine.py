from typing import Dict, Any
from backend.digital_twin.formulas import EffluentSample, RollingStats, effluent_risk, wqi_doe_style
from backend.models.inference import infer_models

class OutletAIEngine:
    """
    Stateful AI monitoring engine processing inference and rolling stats per outlet.
    """
    def __init__(self, outlet_id: str, limits: Dict[str, float]):
        self.outlet_id = outlet_id
        self.limits = limits
        self.cod_stats = RollingStats(window=120)
        self.turb_stats = RollingStats(window=120)

    def update(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Takes sensor payload from MQTT or API and returns risk summary dict.
        Payload expects keys: timestamp, ph, ec_uScm, turbidity_ntu, do_mgL, temp_c, flow_m3_per_h
        """
        sample = EffluentSample(
            timestamp=payload.get("timestamp", 0.0),
            ph=payload.get("ph", 7.0),
            ec_uScm=payload.get("ec_uScm", 500.0),
            turbidity_ntu=payload.get("turbidity_ntu", 10.0),
            do_mgL=payload.get("do_mgL", 8.0),
            temp_c=payload.get("temp_c", 25.0),
            flow_m3_per_h=payload.get("flow_m3_per_h", 50.0)
        )
        
        # Extract predictions and anomaly score with Uncertainty (Phase 2)
        cod_hat, bod_hat, iso_score, cod_std, bod_std = infer_models(sample)

        # Update rolling stats on COD prediction and turbidity
        cod_roll = self.cod_stats.update(cod_hat)
        turb_roll = self.turb_stats.update(sample.turbidity_ntu)

        # Phase 2 Anomaly Detection Blending: Z-scores mapped alongside Isolation Forest
        z_combo = max(abs(cod_roll.get("z", 0)), abs(turb_roll.get("z", 0)))
        anomaly_score = 0.5 * iso_score + 0.5 * min(1.0, z_combo / 3.0)

        # Build full sample including predictions to pass to risk formulas
        full_sample = EffluentSample(
            timestamp=sample.timestamp,
            ph=sample.ph,
            ec_uScm=sample.ec_uScm,
            turbidity_ntu=sample.turbidity_ntu,
            do_mgL=sample.do_mgL,
            temp_c=sample.temp_c,
            flow_m3_per_h=sample.flow_m3_per_h,
            bod_mgL=bod_hat,
            cod_mgL=cod_hat,
            tss_mgL=sample.tss_mgL or 50.0,
            nh3N_mgL=sample.nh3N_mgL or 0.5
        )

        wqi = wqi_doe_style(full_sample)
        risk = effluent_risk(full_sample, self.limits, anomaly_score, wqi)

        level = "NORMAL"
        if risk > 0.7:
            level = "CRITICAL"
        elif risk > 0.4:
            level = "WARNING"

        explanation = {
            "outlet_id": self.outlet_id,
            "risk_level": level,
            "risk_score": risk,
            "cod_pred": cod_hat,
            "cod_std": cod_std,  # Phase 2 Metric
            "bod_pred": bod_hat,
            "bod_std": bod_std,  # Phase 2 Metric
            "confidence_score": min(99.8, max(50.0, 100.0 - (cod_std / max(1.0, cod_hat)) * 100)),
            "iso_anomaly_score": iso_score,
            "cod_z": cod_roll.get("z", 0),
            "turbidity_z": turb_roll.get("z", 0),
            "wqi": wqi,
            "detected_pattern": "Pattern Detected: Industrial Discharge Signature" if anomaly_score > 0.5 or level in ["WARNING", "CRITICAL"] else "Learned baseline behavior normal"
        }

        # If Critical due to anomaly, update detected_pattern
        if level == "CRITICAL" and iso_score > 0.7:
            explanation["detected_pattern"] = "High Anomaly Score (Possible Illegal Discharge)"
        elif cod_hat > self.limits.get("cod", 9999):
            explanation["detected_pattern"] = "Predicted COD Limit Exceeded"

        return explanation
