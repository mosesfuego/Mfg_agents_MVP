#!/usr/bin/env python3
"""
Safety Agent Dashboard
----------------------
Subscribes to MQTT topics `safety/status` and `safety/heartbeat`
and displays live PPE compliance data with agent connection status.

Run with:
    streamlit run dashboard/dashboard.py
"""

import streamlit as st
import paho.mqtt.client as mqtt
import json
import threading
import time
import csv
from pathlib import Path
import pandas as pd
import altair as alt
# ========== MQTT CONFIG ==========
BROKER_ADDRESS = "localhost"
BROKER_PORT = 1883

# Topics
TOPIC_STATUS = "safety/status"
TOPIC_HEARTBEAT = "safety/heartbeat"

# ========== STREAMLIT UI SETUP ==========
st.set_page_config(page_title="Safety Agent Dashboard", page_icon="🦺", layout="centered")
st.title("🦺 Safety Agent Dashboard")

# Placeholders for dynamic content
connection_box = st.empty()
status_box = st.empty()
log_box = st.empty()

# Shared state
latest_data = {
    "ppe_goggles": "—",
    "ppe_gloves": "—",
    "esd_strap": "—",
    "timestamp": "—"
}
log = []

heartbeat_data = {
    "connected": False,
    "last_seen": None
}
LOG_CSV = Path("data/logs/safety_dashboard_log.csv")
LOG_CSV.parent.mkdir(parents=True, exist_ok=True)
# ========== MQTT CALLBACKS ==========
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print(f"[INFO] Connected to MQTT broker at {BROKER_ADDRESS}:{BROKER_PORT}")
        client.subscribe("safety/#")  # subscribe to all safety topics
        print("[INFO] Subscribed to topic: safety/#")
    else:
        print(f"[ERROR] Failed to connect, return code {rc}")

def on_message(client, userdata, msg):
    print(f"[DEBUG] Received on {msg.topic}: {msg.payload.decode()}")
    global latest_data, log, heartbeat_data
    try:
        data = json.loads(msg.payload.decode())

        # 💓 Heartbeat message
        if msg.topic == TOPIC_HEARTBEAT:
            heartbeat_data["connected"] = True
            heartbeat_data["last_seen"] = data.get("timestamp", "—")
            return  # heartbeat does not update PPE log

        # 🦺 PPE status message
        if msg.topic == TOPIC_STATUS:
            latest_data = data
            log.insert(0, data)
            log = log[:10]

            append_to_csv(data)  # ✅ Safe to log PPE messages

    except Exception as e:
        print(f"[ERROR] Failed to parse message: {e}")


def append_to_csv(event: dict, max_rows=1000):
    """Append flattened event to CSV and cap total rows."""

    d = event.get("details", {})

    row = {
        "timestamp": event.get("timestamp", ""),
        "tech_id": event.get("tech_id", ""),
        "severity": event.get("severity", ""),
        "ppe_goggles": d.get("ppe_goggles", ""),
        "ppe_gloves": d.get("ppe_gloves", ""),
        "esd_strap": d.get("esd_strap", ""),
    }

    is_new = not LOG_CSV.exists()
    with open(LOG_CSV, "a", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["timestamp", "tech_id", "severity", "ppe_goggles", "ppe_gloves", "esd_strap"]
        )
        if is_new:
            writer.writeheader()
        writer.writerow(row)

    # Trim file
    with open(LOG_CSV, "r") as f:
        lines = f.readlines()
    if len(lines) > max_rows:
        with open(LOG_CSV, "w") as f:
            f.writelines(lines[-max_rows:])


# ========== MQTT CLIENT SETUP ==========
try:
    client = mqtt.Client(client_id="DashboardClient", protocol=mqtt.MQTTv311)
except TypeError:
    client = mqtt.Client("DashboardClient")

client.on_connect = on_connect
client.on_message = on_message

client.connect(BROKER_ADDRESS, BROKER_PORT, 60)

# Start MQTT loop in a background thread
threading.Thread(target=client.loop_forever, daemon=True).start()
# ========== STREAMLIT DISPLAY LOOP ==========
chart_box = st.empty()  # ✅ placeholder for live chart

while True:
    # 🔄 Reset heartbeat if stale (>10 sec)
    if heartbeat_data["last_seen"] and heartbeat_data["last_seen"] != "—":
        try:
            last_time = time.mktime(time.strptime(heartbeat_data["last_seen"], "%Y-%m-%d %H:%M:%S"))
            if time.time() - last_time > 10:
                heartbeat_data["connected"] = False
        except Exception:
            heartbeat_data["connected"] = False

    # 💓 Display connection status
    if heartbeat_data["connected"]:
        connection_box.success(f"✅ Connected — Last seen {heartbeat_data['last_seen']}")
    else:
        connection_box.error("❌ No heartbeat detected")

    # 🟢🟥 Determine PPE overall status color
    details = latest_data.get("details", {})
    goggles = details.get("ppe_goggles", "—")
    gloves = details.get("ppe_gloves", "—")
    esd = details.get("esd_strap", "—")
    severity = latest_data.get("severity", 0)

    color = "green" if severity == 0 else ("orange" if severity == 1 else "red")

    # Display latest PPE status
    status_box.markdown(
    f"**Status @ {latest_data.get('timestamp','—')}:**  "
    f":{color}[Goggles: {goggles} | Gloves: {gloves} | ESD Strap: {esd} | Severity: {severity}]"
)


    # Display last 10 events
    log_box.write("### 📜 Last 10 Events")
    for e in log:
        d = e.get("details", {})
        st.write(
            f"{e.get('timestamp','—')}: "
            f"Goggles={d.get('ppe_goggles','—')}, "
            f"Gloves={d.get('ppe_gloves','—')}, "
            f"ESD={d.get('esd_strap','—')}, "
            f"Severity={e.get('severity','—')}"
    )


    # ================= TREND CHART =================
    if LOG_CSV.exists():
        try:
            df = pd.read_csv(LOG_CSV)

            # ✅ Ensure proper columns
            expected_cols = {"timestamp", "ppe_goggles", "ppe_gloves", "esd_strap"}
            if not expected_cols.issubset(df.columns):
                print("[WARN] CSV missing expected columns — resetting file.")
                LOG_CSV.unlink(missing_ok=True)
                continue

            if not df.empty:
                df["compliance_score"] = (
    (df["ppe_goggles"].eq("OK").astype(int) +
     df["ppe_gloves"].eq("OK").astype(int) +
     df["esd_strap"].eq("OK").astype(int))
    / 3 * 100
)


                df = df.tail(50)  # last 50 samples

                chart = (
                    alt.Chart(df)
                    .mark_line(point=True)
                    .encode(
                        x="timestamp:T",
                        y=alt.Y("compliance_score:Q", title="PPE Compliance (%)"),
                        tooltip=["timestamp", "compliance_score"]
                    )
                    .properties(title="PPE Compliance Trend (Last 50 Samples)", height=300)
                )

                chart_box.altair_chart(chart, use_container_width=True)
        except Exception as e:
            print(f"[ERROR] Failed to draw chart: {e}")

    time.sleep(1)



