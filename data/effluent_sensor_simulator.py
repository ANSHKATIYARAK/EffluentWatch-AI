import time
import json
import random
import requests
import argparse
import logging
import math

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Effluent-Simulator")

API_URL = "http://127.0.0.1:5000/ingest"

def simulate_outlet(outlet_id: str, is_anomalous: bool = False, t: float = 0.0):
    """
    Generates synthetic water quality sensor data. 
    If is_anomalous is True, simulates a sudden spike in EC and Turbidity indicating illegal discharge.
    """
    # Base normal values
    ph = 7.2 + 0.3 * math.sin(t / 10.0) + random.uniform(-0.1, 0.1)
    ec = 800.0 + 50 * math.sin(t / 8.0) + random.uniform(-20, 20)
    turbidity = 15.0 + 5 * math.cos(t / 5.0) + random.uniform(-2, 2)
    do = 6.5 + 0.5 * math.sin(t / 12.0) + random.uniform(-0.2, 0.2)
    temp = 28.0 + 2.0 * math.sin(t / 24.0) + random.uniform(-0.5, 0.5)
    flow = 120.0 + 10 * math.sin(t / 6.0) + random.uniform(-5, 5)

    if is_anomalous:
        # Spike the EC and Turbidity (e.g., highly concentrated, cloudy chemical waste)
        ec += 2500.0 + random.uniform(-100, 100)
        turbidity += 200.0 + random.uniform(-20, 20)
        ph -= 2.5  # Suddenly acidic
        do -= 3.0  # Drop in dissolved oxygen due to organic load

    payload = {
        "outlet_id": outlet_id,
        "timestamp": time.time() * 1000,
        "ph": round(ph, 2),
        "ec_uScm": round(ec, 2),
        "turbidity_ntu": round(turbidity, 2),
        "do_mgL": round(do, 2),
        "temp_c": round(temp, 2),
        "flow_m3_per_h": round(flow, 2)
    }
    return payload

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--nodes", type=int, default=2, help="Number of outlet nodes to simulate")
    parser.add_argument("--interval", type=float, default=2.0, help="Seconds between data emits")
    parser.add_argument("--anomaly-prob", type=float, default=0.05, help="Probability of an anomaly per tick")
    args = parser.parse_args()

    outlets = [f"OUTLET_{i:03d}" for i in range(1, args.nodes + 1)]
    logger.info(f"Starting simulation for {args.nodes} nodes. Sending to {API_URL}")

    t = 0.0
    while True:
        for outlet_id in outlets:
            # Randomly trigger an anomaly for a specific outlet
            is_anomalous = random.random() < args.anomaly_prob
            
            payload = simulate_outlet(outlet_id, is_anomalous=is_anomalous, t=t)
            
            try:
                resp = requests.post(API_URL, json=payload, timeout=2.0)
                if resp.status_code == 200:
                    summary = resp.json().get("risk_summary", {})
                    level = summary.get("risk_level", "UNKNOWN")
                    score = summary.get("risk_score", 0.0)
                    logger.info(f"{outlet_id} | Risk: {level} ({score:.2f}) | Anomaly? {is_anomalous}")
                else:
                    logger.warning(f"API Error {resp.status_code}: {resp.text}")
            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to connect to API: {e}")
        
        t += 1.0
        time.sleep(args.interval)

if __name__ == "__main__":
    main()
