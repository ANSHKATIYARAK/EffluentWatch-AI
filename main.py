"""
EffluentWatch AI - Main Entry Point
Starts all services: MQTT Subscriber, ML Anomaly Engine, Dashboard
Adapted from IHDT Architecture
"""

import threading
import time
import sys
import os
import signal
import atexit
import logging
import json
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))

# Optional observability layer
try:
    from observability.tracing import init_tracing
except ImportError:
    pass

logger = logging.getLogger("EffluentWatch-Main-Lifecycle")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

mqtt_thread = None
_DEBUG_LOG_PATH = os.path.join(os.path.dirname(__file__), "debug-effluent.log")

def _agent_log(hypothesis_id: str, location: str, message: str, data: dict):
    """Structured logging for anomalies and model decisions"""
    payload = {
        "sessionId": "eff-run1",
        "hypothesisId": hypothesis_id,
        "location": location,
        "message": message,
        "data": data,
        "timestamp": int(time.time() * 1000)
    }
    try:
        with open(_DEBUG_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(payload) + "\n")
    except Exception:
        pass
    
    # Optional HTTP ingestion to observability service
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:7320/ingest/effluent-health",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-Debug-Session-Id": "eff-run1"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=1).read()
    except Exception:
        pass

# Log module load
_agent_log("SYS", "main.py:module", "main_module_loaded", {"file": __file__})

def cleanup():
    logger.info("Initiating graceful shutdown sequence...")
    logger.info("1. Shutting down MQTT subscriber...")
    try:
        from backend.mqtt_handler.subscriber import stop_mqtt_client
        stop_mqtt_client()
    except Exception as e:
        logger.error(f"MQTT shutdown error: {e}")
        
    global mqtt_thread
    if mqtt_thread and mqtt_thread.is_alive():
        mqtt_thread.join(timeout=5)
        if mqtt_thread.is_alive():
            logger.warning("MQTT-Thread did not exit cleanly within 5s grace period.")
        else:
            logger.info("MQTT-Thread exited cleanly.")

    logger.info("2. Closing Redis client... (handled by exiting processes)")
    logger.info("3. Closing DB connections...")
    
    logger.info("4. Shutdown complete.")

atexit.register(cleanup)

def signal_handler(sig, frame):
    logger.info(f"Received signal {sig}, initiating sys.exit(0)")
    sys.exit(0)

signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)

def start_mqtt():
    try:
        from backend.mqtt_handler.subscriber import start_mqtt_client
        start_mqtt_client()
    except ImportError as e:
        logger.error(f"Failed to import MQTT subscriber: {e}")

def start_dashboard():
    try:
        from dashboard.app import app, socketio
        socketio.run(app, host='0.0.0.0', port=5000, debug=False, use_reloader=False)
    except ImportError as e:
        logger.error(f"Failed to import Dashboard app: {e}")
        # fallback blocking loop if no dashboard
        while True:
            time.sleep(1)

def main():
    global mqtt_thread
    _agent_log("SYS", "main.py:main", "main_start", {"pid": os.getpid()})

    print("=" * 60)
    print("  EffluentWatch AI - Industrial Wastewater Monitor")
    print("  Anomaly Detection & ML Soft-Sensing Platform")
    print("=" * 60)
    print()

    # Start MQTT Subscriber in background
    try:
        mqtt_thread = threading.Thread(target=start_mqtt, daemon=True, name="MQTT-Thread")
        mqtt_thread.start()
        _agent_log("SYS", "main.py:main", "mqtt_thread_started", {"thread_name": mqtt_thread.name, "alive": mqtt_thread.is_alive()})
        print("[✓] MQTT Subscriber started for sensor ingestion")
    except Exception as e:
        logger.error(f"Failed to start MQTT subscriber: {e}")
        sys.exit(2)

    time.sleep(1)

    print("[✓] Starting Regulators Dashboard at http://localhost:5000")
    print()
    print("To simulate industrial outlets, run: python data/effluent_sensor_simulator.py")
    print("Press Ctrl+C to stop all services.")
    print()

    try:
        start_dashboard()
    except Exception as e:
        logger.error(f"Dashboard failed or stopped: {e}")

if __name__ == "__main__":
    main()
