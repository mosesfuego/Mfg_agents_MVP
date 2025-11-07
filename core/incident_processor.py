# incident_processor.py

import time

# Temporary in-code config (YAML later)
CONFIG = {
    "ppe_rules": {
        "goggles_required": True,
        "missing_duration_threshold_sec": 5,  # wait before triggering
    }
}

# State memory: track last time tech was safe/unsafe
tech_state = {}  # { tech_id: { "last_seen": timestamp, "goggles_on": bool, "violation_start": None }}

def process_event(event: dict):
    """
    event example:
    {
        "tech_id": "T001",
        "timestamp": 1711234567.55,
        "ppe_goggles": True
    }
    """

    tech_id = event.get("tech_id")
    goggles_on = event.get("ppe_goggles")

    if tech_id not in tech_state:
        tech_state[tech_id] = {
            "last_seen": time.time(),
            "goggles_on": None,
            "violation_start": None
        }

    state = tech_state[tech_id]
    state["last_seen"] = time.time()

    # Track transitions
    if goggles_on is False and state["goggles_on"] != False:
        state["violation_start"] = time.time()
    elif goggles_on is True:
        state["violation_start"] = None

    state["goggles_on"] = goggles_on

    # Check if violation sustained
    if state["violation_start"]:
        duration = time.time() - state["violation_start"]
        if duration >= CONFIG["ppe_rules"]["missing_duration_threshold_sec"]:
            return trigger_incident(tech_id, duration)

    return None


def trigger_incident(tech_id, duration):
    # For MVP: print incident; later → email/webhook/log
    incident = {
        "tech_id": tech_id,
        "type": "PPE_MISSING_GOGGLES",
        "duration_sec": duration,
        "time": time.time()
    }

    print("🚨 INCIDENT:", incident)
    return incident


if __name__ == "__main__":
    # test loop
    import random
    while True:
        evt = {
            "tech_id": "T001",
            "timestamp": time.time(),
            "ppe_goggles": random.choice([True, False])
        }
        process_event(evt)
        time.sleep(1)

