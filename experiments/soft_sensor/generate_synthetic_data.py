import numpy as np
import pandas as pd
import os

def generate_synthetic_data(samples=5000):
    np.random.seed(42)
    
    # Feature X = [pH, EC, turbidity, DO, T, Q]
    ph = np.random.normal(7.0, 1.5, samples)
    ec = np.random.normal(800, 300, samples)
    turbidity = np.random.normal(50, 40, samples)
    do = np.random.normal(6.0, 2.0, samples)
    temp = np.random.normal(25.0, 5.0, samples)
    q = np.random.normal(100.0, 20.0, samples)

    # Clip to realistic bounds
    ph = np.clip(ph, 2, 12)
    ec = np.clip(ec, 100, 3000)
    turbidity = np.clip(turbidity, 1, 500)
    do = np.clip(do, 0, 10)
    
    # Y = [COD, BOD] based on non-linear combination + noise
    # In reality, COD correlates with turbidity and inversely with DO/pH stability
    cod_true = (turbidity * 1.8) + (100 - ph * 8) + (ec * 0.05) + np.random.normal(0, 15, samples)
    cod_true = np.clip(cod_true, 10, 3000)
    
    bod_true = cod_true * np.random.uniform(0.3, 0.6, samples)
    
    df = pd.DataFrame({
        'ph': ph, 'ec_uScm': ec, 'turbidity_ntu': turbidity, 
        'do_mgL': do, 'temp_c': temp, 'flow_m3_per_h': q,
        'cod_mgL': cod_true, 'bod_mgL': bod_true
    })
    
    os.makedirs(os.path.dirname(__file__), exist_ok=True)
    df.to_csv(os.path.join(os.path.dirname(__file__), 'synthetic_lab_data.csv'), index=False)
    print(f"Generated {samples} samples of synthetic lab-calibrated data.")

if __name__ == "__main__":
    generate_synthetic_data()
