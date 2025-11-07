#!/usr/bin/env python3
"""
Safety Agent (Mock)
-------------------
Simulates PPE compliance data and publishes to MQTT broker locally.
Used for testing the Living Workstation MVP.

Topics:
    - safety/status
    - safety/heartbeat
"""

import socket
import argparse
import json
import os
import time
import random
from datetime import datetime
import paho.mqtt.client as mqtt

# ========== MQTT CONFIG ==========
BROKER_ADDRESS = "localhost"
BROKER_PORT = 1883
TOPIC_STATUS = "safety/status"
TOPIC_HEARTBEAT = "safety/heartbeat"

# ========== SYSTEM CONFIG ==========
LOG_PATH = "data/logs/safety_agent_log.json"
hostname = socket.gethostname()

# ========== ARGS ==========
parser = argparse.ArgumentParser(description="Mock Safety Agent")
parser.add_argument("--interval", type=float, default=3.0, help="Interval between updates (sec)")
args = parser.parse_args()

# ========== MQTT CLIENT SETUP ==========
try:
    client = mqtt.Client(client_id="SafetyAgent-Mock", protocol=mqtt.MQTTv311)
except TypeError:
    client = mqtt.Client("SafetyAgent-Mock")

try:
    client.connect(BROKER_ADDRESS, BROKER_PORT, 60)
    print(f"[INFO] Connected to MQTT broker at {BROKER_ADDRESS}:{BROKER_PORT}")
except Exception as e:
    print(f"[ERROR] Could not connect to MQTT broker: {e}")
    exit(1)

# ========== FUNCTIONS ==========
def simulate_ppe_status():
    """Generate random PPE compliance data with severity and context."""
    
    goggles = random.choices(["OK", "MISSING"], weights=[0.8, 0.2])[0]
    gloves = random.choices(["OK", "MISSING"], weights=[0.8, 0.2])[0]
    esd = random.choices(["OK", "LOOSE"], weights=[0.9, 0.1])[0]

    # Determine severity
    severity = 0
    missing_items = []

    if goggles == "MISSING":
        severity = max(severity, 2)
        missing_items.append("goggles")

    if gloves == "MISSING":
        severity = max(severity, 1)
        missing_items.append("gloves")

    if esd == "LOOSE":
        severity = max(severity, 1)
        missing_items.append("esd_strap")

    # Critical scenario (no PPE + high-risk event)
    if goggles == "MISSING" and gloves == "MISSING":
        severity = 3

    return {
        "agent": "ppe_agent_mock",
        "tech_id": "T-001",
        "severity": severity,
        "event": "ppe_status",
        "details": {
            "ppe_goggles": goggles,
            "ppe_gloves": gloves,
            "esd_strap": esd,
            "missing": missing_items
        },
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


def publish_heartbeat(client):
    """Publish heartbeat message to signal the agent is alive."""
    heartbeat = {
        "agent": "SafetyAgent-Mock",
        "host": hostname,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    client.publish(TOPIC_HEARTBEAT, json.dumps(heartbeat))
    print(f"[HEARTBEAT] {heartbeat}")

def save_log(message: dict):
    """Save recent messages for traceability."""
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    logs = []
    if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 0:
        with open(LOG_PATH, "r") as f:
            try:
                logs = json.load(f)
            except json.JSONDecodeError:
                logs = []
    logs.append(message)
    with open(LOG_PATH, "w") as f:
        json.dump(logs[-200:], f, indent=2)  # keep last 200 entries

# ========== MAIN LOOP ==========
def main():
    print("[INFO] Starting Safety Agent mock simulation...")
    while True:
        try:
            # 🦺 Simulate PPE data
            status_data = simulate_ppe_status()
            payload = json.dumps(status_data)

            # 📡 Publish PPE data + heartbeat
            client.publish(TOPIC_STATUS, payload)
            publish_heartbeat(client)

            # 💾 Save locally
            save_log(status_data)

            print(f"[PUBLISHED] {payload}")
            time.sleep(args.interval)

        except KeyboardInterrupt:
            print("\n[INFO] Stopping Safety Agent...")
            break
        except Exception as e:
            print(f"[ERROR] {e}")
            time.sleep(5)

# ========== RUN ==========
if __name__ == "__main__":
    main()

