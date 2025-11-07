#!/usr/bin/env python3
"""
Event Feed API
--------------
A lightweight backend that listens to safety MQTT topics and
provides a simple JSON feed of recent PPE events.

Run:
    uvicorn backend.event_feed:app --reload --port 8000
"""

from fastapi import FastAPI
import paho.mqtt.client as mqtt
import json
import threading
from datetime import datetime

# ========== CONFIG ==========
BROKER_ADDRESS = "localhost"
BROKER_PORT = 1883
TOPIC_STATUS = "safety/status"
MAX_EVENTS = 50  # keep recent 50

app = FastAPI(title="Safety Event Feed", version="0.1")

# Shared event store
events = []

# ========== MQTT CALLBACKS ==========
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print(f"[INFO] Connected to MQTT broker at {BROKER_ADDRESS}:{BROKER_PORT}")
        client.subscribe(TOPIC_STATUS)
    else:
        print(f"[ERROR] Failed to connect, return code {rc}")

def on_message(client, userdata, msg):
    global events
    try:
        payload = json.loads(msg.payload.decode())
        # Determine if it's a violation or OK state
        if any(v != "OK" for k, v in payload.items() if k.startswith("ppe_")):
            event_type = "PPE_VIOLATION"
            details = ", ".join(f"{k}={v}" for k, v in payload.items() if v != "OK")
        else:
            event_type = "PPE_OK"
            details = "All PPE OK"

        event = {
            "timestamp": payload.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            "type": event_type,
            "details": details
        }

        events.insert(0, event)
        events[:] = events[:MAX_EVENTS]  # trim list
        print(f"[EVENT] {event_type}: {details}")

    except Exception as e:
        print(f"[ERROR] Failed to handle MQTT message: {e}")

# ========== MQTT LISTENER THREAD ==========
def start_mqtt_listener():
    client = mqtt.Client(client_id="EventFeedListener", protocol=mqtt.MQTTv311)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER_ADDRESS, BROKER_PORT, 60)
    client.loop_forever()

mqtt_thread = threading.Thread(target=start_mqtt_listener, daemon=True)
mqtt_thread.start()

# ========== FASTAPI ENDPOINTS ==========
@app.get("/events")
def get_events():
    """Return recent PPE-related events."""
    return {"count": len(events), "events": events}


