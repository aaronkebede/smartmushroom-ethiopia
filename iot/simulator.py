#!/usr/bin/env python3
"""
SmartMushroom-Ethiopia ESP32 Telemetry & Offline-Sync Simulator (stdlib only).

Usage examples:
  # Send a single live reading
  python3 iot/simulator.py --unit ESP32-ECUSTA-01 --key sme_demo_ecusta_room_01_key --once

  # Trigger a fruiting-stage humidity drop anomaly to test dashboard alerts
  python3 iot/simulator.py --unit ESP32-ECUSTA-01 --key sme_demo_ecusta_room_01_key --once --anomaly

  # Simulate a Wi-Fi outage buffering 8 readings locally, then batch-syncing on reconnect
  python3 iot/simulator.py --unit ESP32-DORE-01 --key sme_demo_dore_room_01_key --offline-burst 8

  # Continuous stream every 10 seconds
  python3 iot/simulator.py --unit ESP32-ECUSTA-01 --key sme_demo_ecusta_room_01_key --interval 10
"""

import argparse
import json
import math
import random
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path


def make_reading(device_uid: str, ts: datetime, anomaly: bool = False, offline: bool = False, with_co2: bool = True):
    hour = ts.hour + ts.minute / 60.0
    diurnal = math.sin((hour - 8) / 24.0 * 2 * math.pi)
    if anomaly:
        temp = round(random.uniform(27.5, 29.6), 1)
        hum = round(random.uniform(61.0, 68.5), 1)
        co2 = round(random.uniform(1280, 1540), 0) if with_co2 else None
        sub = round(temp + random.uniform(1.0, 1.8), 1)
    else:
        temp = round(21.5 + 1.8 * diurnal + random.uniform(-0.5, 0.5), 1)
        hum = round(84.5 - 3.5 * diurnal + random.uniform(-1.5, 1.5), 1)
        co2 = round(730 + random.uniform(-60, 110), 0) if with_co2 else None
        sub = round(temp + 0.9 + random.uniform(-0.2, 0.3), 1)
    return {
        "client_reading_id": f"sim-{device_uid}-{uuid.uuid4().hex[:12]}",
        "recorded_at": ts.isoformat(),
        "temperature_c": temp,
        "humidity_pct": hum,
        "co2_ppm": co2,
        "substrate_temp_c": sub,
        "rssi_dbm": random.randint(-76, -50),
        "battery_v": round(random.uniform(3.85, 4.18), 2),
        "synced_from_offline": offline,
    }


def post_json(url: str, key: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={"Content-Type": "application/json", "X-Device-Key": key},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description="SmartMushroom-Ethiopia ESP32 Simulator")
    parser.add_argument("--server", default="http://127.0.0.1:8000", help="Backend base URL")
    parser.add_argument("--unit", default="ESP32-ECUSTA-01", help="Device UID")
    parser.add_argument("--key", default="sme_demo_ecusta_room_01_key", help="Device API key")
    parser.add_argument("--queue-file", default="/tmp/smartmushroom_offline_queue.jsonl")
    parser.add_argument("--interval", type=int, default=10, help="Seconds between live samples")
    parser.add_argument("--once", action="store_true", help="Send one live reading and exit")
    parser.add_argument("--anomaly", action="store_true", help="Emit out-of-range temperature/humidity reading")
    parser.add_argument("--offline-burst", type=int, default=0, help="Buffer N readings locally then batch-sync")
    args = parser.parse_args()

    qpath = Path(args.queue_file)
    with_co2 = "ECUSTA-01" in args.unit

    if args.offline_burst > 0:
        print(f"[OFFLINE] Simulating Wi-Fi outage: buffering {args.offline_burst} readings to {qpath}...")
        now = datetime.now(timezone.utc)
        buffered = []
        with qpath.open("a", encoding="utf-8") as fh:
            for i in range(args.offline_burst, 0, -1):
                r = make_reading(args.unit, now - timedelta(minutes=i * 5), anomaly=args.anomaly, offline=True, with_co2=with_co2)
                fh.write(json.dumps(r) + "\n")
                buffered.append(r)
        print(f"[RECONNECT] Flushing {len(buffered)} buffered readings via POST /api/v1/ingest/batch...")
        res = post_json(f"{args.server}/api/v1/ingest/batch", args.key, {"readings": buffered})
        print(f"[SYNCED] Server response: {json.dumps(res)}")
        if qpath.exists():
            qpath.unlink()
        return

    while True:
        reading = make_reading(args.unit, datetime.now(timezone.utc), anomaly=args.anomaly, offline=False, with_co2=with_co2)
        try:
            res = post_json(f"{args.server}/api/v1/ingest", args.key, reading)
            print(f"[LIVE] {reading['temperature_c']}°C, {reading['humidity_pct']}% RH -> {res}")
        except urllib.error.URLError as exc:
            print(f"[BUFFER] Server unreachable ({exc}) — saving to {qpath}")
            reading["synced_from_offline"] = True
            with qpath.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(reading) + "\n")
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()

