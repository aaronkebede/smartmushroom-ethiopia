import math
import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Alert,
    EnvironmentalThreshold,
    ProductionUnit,
    Sensor,
    SensorReading,
    User,
)
from app.schemas import (
    AlertActionRequest,
    BatchIngestRequest,
    ReadingIngestItem,
    SensorCreate,
    SensorUpdate,
    SimulateReadingRequest,
    ThresholdCreate,
    ThresholdUpdate,
)
from app.security import (
    assert_record_unit_access,
    authenticate_device,
    enforce_unit_scope,
    generate_device_api_key,
    get_current_user,
    log_audit,
    require_roles,
)
from app.services.alerts import (
    compute_sensor_online,
    evaluate_reading_alerts,
    validate_reading,
)
from app.services.reports import build_csv_bytes

router = APIRouter(prefix="/api/v1", tags=["IoT Environmental Monitoring"])


def _normalize_dt(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _ingest_single(db: Session, sensor: Sensor, item: ReadingIngestItem) -> dict:
    if item.client_reading_id:
        existing = (
            db.query(SensorReading)
            .filter(SensorReading.client_reading_id == item.client_reading_id)
            .first()
        )
        if existing:
            return {"status": "duplicate_ignored", "reading_id": existing.id}

    is_valid, note = validate_reading(
        item.temperature_c, item.humidity_pct, item.co2_ppm, item.substrate_temp_c
    )
    recorded_at = _normalize_dt(item.recorded_at)
    now = datetime.now(timezone.utc)

    reading = SensorReading(
        client_reading_id=item.client_reading_id,
        sensor_id=sensor.id,
        unit_id=sensor.unit_id,
        batch_id=item.batch_id,
        recorded_at=recorded_at,
        received_at=now,
        synced_from_offline=item.synced_from_offline,
        temperature_c=item.temperature_c,
        humidity_pct=item.humidity_pct,
        co2_ppm=item.co2_ppm,
        substrate_temp_c=item.substrate_temp_c,
        light_lux=item.light_lux,
        rssi_dbm=item.rssi_dbm,
        battery_v=item.battery_v,
        is_valid=is_valid,
        validation_note=note,
    )
    db.add(reading)
    db.flush()

    if not sensor.last_seen_at or recorded_at >= _normalize_dt(sensor.last_seen_at):
        sensor.last_seen_at = recorded_at
    if item.synced_from_offline:
        sensor.last_buffered_sync_at = now

    alerts = evaluate_reading_alerts(db, sensor, reading)
    return {
        "status": "accepted" if is_valid else "flagged_invalid",
        "reading_id": reading.id,
        "validation_note": note,
        "alerts_triggered": len(alerts),
    }


@router.post("/ingest", status_code=201)
def ingest_reading(
    item: ReadingIngestItem,
    sensor: Sensor = Depends(authenticate_device),
    db: Session = Depends(get_db),
):
    result = _ingest_single(db, sensor, item)
    db.commit()
    return {"device_uid": sensor.device_uid, **result}


@router.post("/ingest/batch", status_code=201)
def ingest_batch(
    payload: BatchIngestRequest,
    sensor: Sensor = Depends(authenticate_device),
    db: Session = Depends(get_db),
):
    accepted = 0
    duplicates = 0
    flagged = 0
    alerts_total = 0
    for item in payload.readings:
        res = _ingest_single(db, sensor, item)
        if res["status"] == "accepted":
            accepted += 1
        elif res["status"] == "duplicate_ignored":
            duplicates += 1
        else:
            flagged += 1
        alerts_total += res.get("alerts_triggered", 0)
    db.commit()
    return {
        "device_uid": sensor.device_uid,
        "received": len(payload.readings),
        "accepted": accepted,
        "duplicates_ignored": duplicates,
        "flagged_invalid": flagged,
        "alerts_triggered": alerts_total,
    }


@router.get("/sensors")
def list_sensors(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_unit = enforce_unit_scope(user, unit_id)
    q = db.query(Sensor).order_by(Sensor.unit_id.asc(), Sensor.id.asc())
    if scoped_unit is not None:
        q = q.filter(Sensor.unit_id == scoped_unit)
    sensors = q.all()
    now = datetime.now(timezone.utc)
    result = []
    for s in sensors:
        online, mins_ago = compute_sensor_online(s, now)
        latest = (
            db.query(SensorReading)
            .filter(SensorReading.sensor_id == s.id)
            .order_by(SensorReading.recorded_at.desc())
            .first()
        )
        reading_count = db.query(SensorReading).filter(SensorReading.sensor_id == s.id).count()
        offline_synced_count = (
            db.query(SensorReading)
            .filter(SensorReading.sensor_id == s.id, SensorReading.synced_from_offline.is_(True))
            .count()
        )
        result.append({
            "id": s.id,
            "device_uid": s.device_uid,
            "name": s.name,
            "unit_id": s.unit_id,
            "unit_name": s.unit.name if s.unit else "",
            "sensor_type": s.sensor_type,
            "hardware_model": s.hardware_model,
            "has_co2": s.has_co2,
            "has_light": s.has_light,
            "has_substrate_probe": s.has_substrate_probe,
            "location_label": s.location_label,
            "api_key_prefix": s.api_key_prefix,
            "firmware_version": s.firmware_version,
            "sampling_interval_sec": s.sampling_interval_sec,
            "offline_threshold_min": s.offline_threshold_min,
            "is_active": s.is_active,
            "is_online": online,
            "minutes_since_seen": mins_ago,
            "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
            "last_buffered_sync_at": s.last_buffered_sync_at.isoformat() if s.last_buffered_sync_at else None,
            "total_readings": reading_count,
            "offline_synced_readings": offline_synced_count,
            "latest": (
                {
                    "temperature_c": latest.temperature_c,
                    "humidity_pct": latest.humidity_pct,
                    "co2_ppm": latest.co2_ppm,
                    "substrate_temp_c": latest.substrate_temp_c,
                    "rssi_dbm": latest.rssi_dbm,
                    "battery_v": latest.battery_v,
                    "recorded_at": latest.recorded_at.isoformat(),
                    "is_valid": latest.is_valid,
                    "synced_from_offline": latest.synced_from_offline,
                }
                if latest
                else None
            ),
        })
    return result


@router.post("/sensors", status_code=201)
def create_sensor(
    payload: SensorCreate,
    user: User = Depends(require_roles(["admin", "iot_officer"])),
    db: Session = Depends(get_db),
):
    if db.query(Sensor).filter(Sensor.device_uid == payload.device_uid).first():
        raise HTTPException(status_code=400, detail="Device UID already registered.")
    if not db.query(ProductionUnit).filter(ProductionUnit.id == payload.unit_id).first():
        raise HTTPException(status_code=404, detail="Production unit not found.")
    raw_key, prefix, key_hash = generate_device_api_key()
    sensor = Sensor(
        **payload.model_dump(),
        api_key_hash=key_hash,
        api_key_prefix=prefix,
        is_active=True,
    )
    db.add(sensor)
    db.flush()
    log_audit(db, user, "CREATE_SENSOR", "sensor", sensor.id, sensor.unit_id, {"device_uid": sensor.device_uid})
    db.commit()
    return {
        "id": sensor.id,
        "device_uid": sensor.device_uid,
        "name": sensor.name,
        "api_key": raw_key,
        "api_key_prefix": prefix,
        "note": "Save this API key now — it is hashed in the database and cannot be retrieved again.",
    }


@router.patch("/sensors/{sensor_id}")
def update_sensor(
    sensor_id: int,
    payload: SensorUpdate,
    user: User = Depends(require_roles(["admin", "iot_officer"])),
    db: Session = Depends(get_db),
):
    sensor = db.query(Sensor).filter(Sensor.id == sensor_id).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(sensor, k, v)
    log_audit(
        db, user,
        "DEACTIVATE_SENSOR" if updates.get("is_active") is False else "UPDATE_SENSOR",
        "sensor", sensor.id, sensor.unit_id, updates,
    )
    db.commit()
    return {"id": sensor.id, "device_uid": sensor.device_uid, "is_active": sensor.is_active}


@router.post("/sensors/{sensor_id}/rotate-key")
def rotate_sensor_key(
    sensor_id: int,
    user: User = Depends(require_roles(["admin", "iot_officer"])),
    db: Session = Depends(get_db),
):
    sensor = db.query(Sensor).filter(Sensor.id == sensor_id).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found.")
    raw_key, prefix, key_hash = generate_device_api_key()
    sensor.api_key_hash = key_hash
    sensor.api_key_prefix = prefix
    log_audit(db, user, "ROTATE_SENSOR_KEY", "sensor", sensor.id, sensor.unit_id)
    db.commit()
    return {"id": sensor.id, "device_uid": sensor.device_uid, "api_key": raw_key, "api_key_prefix": prefix}


@router.post("/sensors/simulate")
def simulate_sensor_reading(
    payload: SimulateReadingRequest,
    user: User = Depends(require_roles(["admin", "iot_officer", "technical_officer"])),
    db: Session = Depends(get_db),
):
    """Prototype demo helper: simulate live ESP32 reading or buffered microSD offline sync burst."""
    sensor = db.query(Sensor).filter(Sensor.id == payload.sensor_id).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found.")
    if not sensor.is_active:
        raise HTTPException(status_code=400, detail="Sensor is deactivated.")

    now = datetime.now(timezone.utc)
    rng = random.Random()
    results = []

    if payload.offline_buffer_count > 0:
        # Simulate microSD buffered burst syncing back after a Wi-Fi outage!
        for i in range(payload.offline_buffer_count, 0, -1):
            ts = now - timedelta(minutes=i * 5)
            temp = round(22.0 + math.sin(i) * 1.4 + rng.uniform(-0.3, 0.3), 1)
            hum = round(84.0 - math.cos(i) * 2.5 + rng.uniform(-1.0, 1.0), 1)
            item = ReadingIngestItem(
                client_reading_id=f"sim-offline-{sensor.device_uid}-{uuid.uuid4().hex[:10]}",
                recorded_at=ts,
                temperature_c=temp,
                humidity_pct=hum,
                co2_ppm=round(740 + rng.uniform(-50, 80), 0) if sensor.has_co2 else None,
                substrate_temp_c=round(temp + 0.9, 1) if sensor.has_substrate_probe else None,
                rssi_dbm=rng.randint(-78, -58),
                battery_v=round(rng.uniform(3.85, 4.10), 2),
                synced_from_offline=True,
            )
            results.append(_ingest_single(db, sensor, item))
    else:
        if payload.trigger_anomaly:
            temp = payload.temperature_c if payload.temperature_c is not None else 28.4
            hum = payload.humidity_pct if payload.humidity_pct is not None else 63.5
            co2 = payload.co2_ppm if payload.co2_ppm is not None else (1420.0 if sensor.has_co2 else None)
            sub_t = payload.substrate_temp_c if payload.substrate_temp_c is not None else (29.8 if sensor.has_substrate_probe else None)
        else:
            temp = payload.temperature_c if payload.temperature_c is not None else round(21.4 + rng.uniform(-0.8, 1.2), 1)
            hum = payload.humidity_pct if payload.humidity_pct is not None else round(85.0 + rng.uniform(-2.0, 3.0), 1)
            co2 = payload.co2_ppm if payload.co2_ppm is not None else (round(720 + rng.uniform(-60, 110), 0) if sensor.has_co2 else None)
            sub_t = payload.substrate_temp_c if payload.substrate_temp_c is not None else (round(temp + 0.8, 1) if sensor.has_substrate_probe else None)

        item = ReadingIngestItem(
            client_reading_id=f"sim-live-{sensor.device_uid}-{uuid.uuid4().hex[:10]}",
            recorded_at=now,
            temperature_c=temp,
            humidity_pct=hum,
            co2_ppm=co2,
            substrate_temp_c=sub_t,
            rssi_dbm=rng.randint(-70, -50),
            battery_v=round(rng.uniform(3.95, 4.18), 2),
            synced_from_offline=False,
        )
        results.append(_ingest_single(db, sensor, item))

    log_audit(
        db, user, "SIMULATE_SENSOR_DATA", "sensor", sensor.id, sensor.unit_id,
        {"count": len(results), "offline_buffer": payload.offline_buffer_count > 0, "anomaly": payload.trigger_anomaly},
    )
    db.commit()
    return {
        "device_uid": sensor.device_uid,
        "ingested_count": len(results),
        "alerts_triggered": sum(r.get("alerts_triggered", 0) for r in results),
        "results": results,
    }


@router.get("/readings")
def get_readings(
    unit_id: Optional[int] = None,
    sensor_id: Optional[int] = None,
    range_key: str = Query(default="24h", alias="range"),  # 1h | 24h | 7d | 30d | custom
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    limit: int = Query(default=600, ge=1, le=2000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_unit = enforce_unit_scope(user, unit_id)
    now = datetime.now(timezone.utc)
    if range_key == "1h":
        since = now - timedelta(hours=1)
        until = now
    elif range_key == "24h":
        since = now - timedelta(hours=24)
        until = now
    elif range_key == "7d":
        since = now - timedelta(days=7)
        until = now
    elif range_key == "30d":
        since = now - timedelta(days=30)
        until = now
    elif range_key == "custom" and start:
        since = _normalize_dt(start)
        until = _normalize_dt(end) if end else now
    else:
        since = now - timedelta(hours=24)
        until = now

    q = db.query(SensorReading).filter(
        SensorReading.recorded_at >= since,
        SensorReading.recorded_at <= until,
    )
    if scoped_unit is not None:
        q = q.filter(SensorReading.unit_id == scoped_unit)
    if sensor_id is not None:
        sensor = db.query(Sensor).filter(Sensor.id == sensor_id).first()
        if sensor:
            assert_record_unit_access(user, sensor.unit_id)
        q = q.filter(SensorReading.sensor_id == sensor_id)

    rows = q.order_by(SensorReading.recorded_at.asc()).limit(limit).all()
    sensor_lookup = {s.id: s.name for s in db.query(Sensor).all()}

    valid_temps = [r.temperature_c for r in rows if r.is_valid and r.temperature_c is not None]
    valid_hums = [r.humidity_pct for r in rows if r.is_valid and r.humidity_pct is not None]
    offline_synced = sum(1 for r in rows if r.synced_from_offline)
    invalid_count = sum(1 for r in rows if not r.is_valid)

    return {
        "range": range_key,
        "since": since.isoformat(),
        "until": until.isoformat(),
        "count": len(rows),
        "summary": {
            "avg_temp_c": round(sum(valid_temps) / len(valid_temps), 1) if valid_temps else None,
            "min_temp_c": round(min(valid_temps), 1) if valid_temps else None,
            "max_temp_c": round(max(valid_temps), 1) if valid_temps else None,
            "avg_humidity_pct": round(sum(valid_hums) / len(valid_hums), 1) if valid_hums else None,
            "min_humidity_pct": round(min(valid_hums), 1) if valid_hums else None,
            "max_humidity_pct": round(max(valid_hums), 1) if valid_hums else None,
            "offline_synced_count": offline_synced,
            "invalid_flagged_count": invalid_count,
        },
        "readings": [
            {
                "id": r.id,
                "sensor_id": r.sensor_id,
                "sensor_name": sensor_lookup.get(r.sensor_id, f"Sensor {r.sensor_id}"),
                "unit_id": r.unit_id,
                "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
                "received_at": r.received_at.isoformat() if r.received_at else None,
                "synced_from_offline": r.synced_from_offline,
                "temperature_c": r.temperature_c,
                "humidity_pct": r.humidity_pct,
                "co2_ppm": r.co2_ppm,
                "substrate_temp_c": r.substrate_temp_c,
                "is_valid": r.is_valid,
                "validation_note": r.validation_note,
            }
            for r in rows
        ],
    }


@router.get("/readings/export.csv")
def export_readings_csv(
    unit_id: Optional[int] = None,
    sensor_id: Optional[int] = None,
    range_key: str = Query(default="7d", alias="range"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = get_readings(unit_id=unit_id, sensor_id=sensor_id, range_key=range_key, start=None, end=None, limit=2000, user=user, db=db)
    headers = ["recorded_at", "sensor_name", "temperature_c", "humidity_pct", "co2_ppm", "substrate_temp_c", "synced_from_offline", "is_valid", "validation_note"]
    rows = [[r[h] for h in headers] for r in data["readings"]]
    csv_bytes = build_csv_bytes(headers, rows)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="sensor_readings_{range_key}.csv"'},
    )


@router.get("/thresholds")
def list_thresholds(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(EnvironmentalThreshold).order_by(EnvironmentalThreshold.strain_name.asc(), EnvironmentalThreshold.production_stage.asc())
    if unit_id is not None:
        q = q.filter((EnvironmentalThreshold.unit_id == unit_id) | (EnvironmentalThreshold.unit_id.is_(None)))
    rows = q.all()
    unit_lookup = {u.id: u.name for u in db.query(ProductionUnit).all()}
    return [
        {
            "id": t.id,
            "strain_name": t.strain_name,
            "production_stage": t.production_stage,
            "unit_id": t.unit_id,
            "unit_name": unit_lookup.get(t.unit_id) if t.unit_id else "Global Default",
            "temp_min": t.temp_min,
            "temp_max": t.temp_max,
            "humidity_min": t.humidity_min,
            "humidity_max": t.humidity_max,
            "co2_max": t.co2_max,
            "substrate_temp_min": t.substrate_temp_min,
            "substrate_temp_max": t.substrate_temp_max,
            "recommended_action": t.recommended_action,
            "is_active": t.is_active,
            "updated_at": t.updated_at.isoformat() if t.updated_at else None,
        }
        for t in rows
    ]


@router.post("/thresholds", status_code=201)
def create_threshold(
    payload: ThresholdCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "iot_officer"])),
    db: Session = Depends(get_db),
):
    if payload.temp_min >= payload.temp_max or payload.humidity_min >= payload.humidity_max:
        raise HTTPException(status_code=400, detail="Minimum threshold must be lower than maximum.")
    t = EnvironmentalThreshold(**payload.model_dump(), updated_by_id=user.id)
    db.add(t)
    db.flush()
    log_audit(db, user, "CREATE_THRESHOLD", "threshold", t.id, t.unit_id, payload.model_dump())
    db.commit()
    return {"id": t.id, "strain_name": t.strain_name, "production_stage": t.production_stage}


@router.patch("/thresholds/{threshold_id}")
def update_threshold(
    threshold_id: int,
    payload: ThresholdUpdate,
    user: User = Depends(require_roles(["admin", "technical_officer", "iot_officer"])),
    db: Session = Depends(get_db),
):
    t = db.query(EnvironmentalThreshold).filter(EnvironmentalThreshold.id == threshold_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Threshold not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(t, k, v)
    if t.temp_min >= t.temp_max or t.humidity_min >= t.humidity_max:
        raise HTTPException(status_code=400, detail="Minimum threshold must be lower than maximum.")
    t.updated_by_id = user.id
    log_audit(db, user, "UPDATE_THRESHOLD", "threshold", t.id, t.unit_id, updates)
    db.commit()
    return {"id": t.id, "updated": True}


@router.get("/alerts")
def list_alerts(
    unit_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_unit = enforce_unit_scope(user, unit_id)
    q = db.query(Alert).order_by(Alert.created_at.desc())
    if scoped_unit is not None:
        q = q.filter(Alert.unit_id == scoped_unit)
    if status_filter:
        q = q.filter(Alert.status == status_filter)
    rows = q.limit(limit).all()
    return [
        {
            "id": a.id,
            "unit_id": a.unit_id,
            "unit_name": a.unit.name if a.unit else "",
            "sensor_id": a.sensor_id,
            "sensor_name": a.sensor.name if a.sensor else None,
            "alert_type": a.alert_type,
            "severity": a.severity,
            "production_stage": a.production_stage,
            "measured_value": a.measured_value,
            "threshold_min": a.threshold_min,
            "threshold_max": a.threshold_max,
            "unit_symbol": a.unit_symbol,
            "message": a.message,
            "recommended_action": a.recommended_action,
            "status": a.status,
            "created_at": a.created_at.isoformat() if a.created_at else None,
            "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
            "resolution_note": a.resolution_note,
        }
        for a in rows
    ]


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    payload: AlertActionRequest,
    user: User = Depends(require_roles(["admin", "project_manager", "technical_officer", "iot_officer", "community_leader"])),
    db: Session = Depends(get_db),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    assert_record_unit_access(user, alert.unit_id)
    alert.status = "acknowledged"
    alert.acknowledged_by_id = user.id
    alert.acknowledged_at = datetime.now(timezone.utc)
    if payload.note:
        alert.resolution_note = payload.note
    log_audit(db, user, "ACKNOWLEDGE_ALERT", "alert", alert.id, alert.unit_id, {"note": payload.note})
    db.commit()
    return {"id": alert.id, "status": alert.status}


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: int,
    payload: AlertActionRequest,
    user: User = Depends(require_roles(["admin", "project_manager", "technical_officer", "iot_officer", "community_leader"])),
    db: Session = Depends(get_db),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    assert_record_unit_access(user, alert.unit_id)
    alert.status = "resolved"
    alert.resolved_by_id = user.id
    alert.resolved_at = datetime.now(timezone.utc)
    if payload.note:
        alert.resolution_note = payload.note
    log_audit(db, user, "RESOLVE_ALERT", "alert", alert.id, alert.unit_id, {"note": payload.note})
    db.commit()
    return {"id": alert.id, "status": alert.status}

