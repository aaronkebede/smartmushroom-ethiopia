#!/usr/bin/env python3
"""
Optional MQTT -> FastAPI HTTP Bridge for Mosquitto deployments.

Subscribes to:  smartmushroom/+/telemetry
Payload format: JSON matching ReadingIngestItem plus optional "api_key"
Environment:
  MQTT_HOST=localhost  MQTT_PORT=1883  BACKEND_URL=http://127.0.0.1:8000
  DEVICE_KEYS_JSON='{"ESP32-ECUSTA-01":"sme_demo_ecusta_room_01_key"}'

Install paho-mqtt only if using MQTT: pip install paho-mqtt
"""

import json
import os
import urllib.request

import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
DEVICE_KEYS = json.loads(os.getenv("DEVICE_KEYS_JSON", "{}"))


def on_connect(client, _userdata, _flags, rc):
    print(f"[MQTT] Connected (rc={rc}), subscribing to smartmushroom/+/telemetry")
    client.subscribe("smartmushroom/+/telemetry")


def on_message(_client, _userdata, msg):
    parts = msg.topic.split("/")
    device_uid = parts[1] if len(parts) >= 3 else "UNKNOWN"
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        api_key = payload.pop("api_key", None) or DEVICE_KEYS.get(device_uid)
        if not api_key:
            print(f"[MQTT] Missing API key for {device_uid}, skipping.")
            return
        req = urllib.request.Request(
            f"{BACKEND_URL}/api/v1/ingest",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json", "X-Device-Key": api_key},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            print(f"[MQTT] Forwarded {device_uid} -> {resp.status}")
    except Exception as exc:
        print(f"[MQTT] Error handling {device_uid}: {exc}")


if __name__ == "__main__":
    c = mqtt.Client()
    c.on_connect = on_connect
    c.on_message = on_message
    c.connect(MQTT_HOST, MQTT_PORT, 60)
    c.loop_forever()

