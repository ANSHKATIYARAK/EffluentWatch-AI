import pandas as pd
import numpy as np
import os
import joblib
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_absolute_error

def train():
    data_path = os.path.join(os.path.dirname(__file__), 'synthetic_lab_data.csv')
    if not os.path.exists(data_path):
        print("Data not found. Run generate_synthetic_data.py first.")
        return
        
    df = pd.read_csv(data_path)
    X = df[['ph', 'temp_c', 'ec_uScm', 'turbidity_ntu', 'do_mgL', 'flow_m3_per_h']]
    y_cod = df['cod_mgL']
    y_bod = df['bod_mgL']
    
    X_train, X_test, y_cod_train, y_cod_test, y_bod_train, y_bod_test = train_test_split(
        X, y_cod, y_bod, test_size=0.2, random_state=42
    )
    
    print("Training COD RandomForestRegressor...")
    rf_cod = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42)
    rf_cod.fit(X_train, y_cod_train)
    cod_preds = rf_cod.predict(X_test)
    
    print("Training BOD RandomForestRegressor...")
    rf_bod = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42)
    rf_bod.fit(X_train, y_bod_train)
    bod_preds = rf_bod.predict(X_test)
    
    # Metrics
    print("\n--- Model Validation Results (Hold-out Test Set) ---")
    print(f"COD R2 Score : {r2_score(y_cod_test, cod_preds):.3f}")
    print(f"COD MAE      : {mean_absolute_error(y_cod_test, cod_preds):.2f} mg/L")
    print(f"BOD R2 Score : {r2_score(y_bod_test, bod_preds):.3f}")
    print(f"BOD MAE      : {mean_absolute_error(y_bod_test, bod_preds):.2f} mg/L")
    
    print("\nTraining IsolationForest (Unsupervised) for anomaly detection...")
    from sklearn.ensemble import IsolationForest
    iso = IsolationForest(contamination=0.05, random_state=42)
    iso.fit(X)
    
    # Save Models matching production inference expectations
    models_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'backend', 'models', 'trained_models')
    os.makedirs(models_dir, exist_ok=True)
    joblib.dump(rf_cod, os.path.join(models_dir, 'rf_cod.pkl'))
    joblib.dump(rf_bod, os.path.join(models_dir, 'rf_bod.pkl'))
    joblib.dump(iso, os.path.join(models_dir, 'iso_effluent.pkl'))
    
    print(f"\nPhase 2 Models successfully saved to {models_dir}")

if __name__ == "__main__":
    train()
