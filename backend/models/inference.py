import numpy as np
import joblib
import os
import logging
from backend.digital_twin.formulas import EffluentSample

logger = logging.getLogger("EffluentWatch-Inference")

MODEL_DIR = os.path.join(os.path.dirname(__file__), "trained_models")

rf_cod = None
rf_bod = None
iso = None

def load_models():
    global rf_cod, rf_bod, iso
    try:
        if os.path.exists(os.path.join(MODEL_DIR, "rf_cod.pkl")):
            rf_cod = joblib.load(os.path.join(MODEL_DIR, "rf_cod.pkl"))
            rf_bod = joblib.load(os.path.join(MODEL_DIR, "rf_bod.pkl"))
            iso = joblib.load(os.path.join(MODEL_DIR, "iso_effluent.pkl"))
            logger.info("Successfully loaded EffluentWatch ML Models.")
        else:
            logger.warning("ML Models not found in %s! Using synthetic fallback inference.", MODEL_DIR)
    except Exception as e:
        logger.error(f"Failed to load models: {e}")

load_models()

def infer_models(sample: EffluentSample):
    """
    Phase 2 Inference: Predict COD, BOD and anomaly score with Uncertainty (±).
    """
    if rf_cod is None or rf_bod is None or iso is None:
        # Synthetic fallback for MVP Phase 2 testing
        cod_hat = sample.turbidity_ntu * 1.5 + (100 - sample.ph * 10) + 10
        bod_hat = cod_hat * 0.4
        
        # Phase 2 Uncertainty: higher turbidity = higher variance/uncertainty
        cod_std = 2.0 + (sample.turbidity_ntu * 0.1)
        bod_std = cod_std * 0.4

        iso_score = 0.0
        if sample.ec_uScm > 2000 or sample.turbidity_ntu > 150:
            iso_score = 0.8
        return cod_hat, bod_hat, iso_score, cod_std, bod_std

    x = np.array([[sample.ph, sample.temp_c, sample.ec_uScm,
                   sample.turbidity_ntu, sample.do_mgL, sample.flow_m3_per_h]])
                   
    # If using actual trees, we could extract per-tree variance, using mock std for now
    cod_hat = float(rf_cod.predict(x)[0])
    bod_hat = float(rf_bod.predict(x)[0])
    cod_std = float(np.std([tree.predict(x)[0] for tree in rf_cod.estimators_])) if hasattr(rf_cod, 'estimators_') else 5.0
    bod_std = float(np.std([tree.predict(x)[0] for tree in rf_bod.estimators_])) if hasattr(rf_bod, 'estimators_') else 2.0
    
    iso_score = float(-iso.decision_function(x)[0])
    return cod_hat, bod_hat, iso_score, cod_std, bod_std
