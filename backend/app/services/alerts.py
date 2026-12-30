from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models import (
    Alert,
    EnvironmentalThreshold,
    ProductionBatch,
    Sensor,
    SensorReading,
    stage_to_env_key,
)


def validate_reading(
    temperature_c: Optional[float],
    humidity_pct: Optional[float],
    co2_ppm: Optional[float],
    substrate_temp_c: Optional[float],
) -> tuple[bool, Optional[str]]:
    notes = []
    if temperature_c is None and humidity_pct is None and co2_ppm is None and substrate_temp_c is None:
        return False, "No numeric sensor measurements provided"
    if temperature_c is not None and not (-10.0 <= temperature_c <= 65.0):
        notes.append(f"Temperature {temperature_c}°C outside physical sensor bounds (-10 to 65°C)")
    if humidity_pct is not None and not (0.0 <= humidity_pct <= 100.0):
        notes.append(f"Humidity {humidity_pct}% outside physical bounds (0 to 100%)")
    if co2_ppm is not None and not (250.0 <= co2_ppm <= 20000.0):
        notes.append(f"CO2 {co2_ppm} ppm outside expected bounds (250 to 20,000 ppm)")
    if substrate_temp_c is not None and not (-5.0 <= substrate_temp_c <= 85.0):
        notes.append(f"Substrate temperature {substrate_temp_c}°C outside physical bounds (-5 to 85°C)")
    if notes:
        return False, "; ".join(notes)
    return True, None


def get_active_batch_for_unit(db: Session, unit_id: int) -> Optional[ProductionBatch]:
    return (
        db.query(ProductionBatch)
        .filter(ProductionBatch.unit_id == unit_id, ProductionBatch.status == "active")
        .order_by(ProductionBatch.current_stage.desc(), ProductionBatch.updated_at.desc())
        .first()
    )


def get_applicable_threshold(
    db: Session,
    unit_id: int,
    stage_key: str,
    strain_name: str = "Pleurotus ostreatus",
) -> Optional[EnvironmentalThreshold]:
    # Priority: unit+strain+stage -> unit+stage -> global+strain+stage -> global+stage
    candidates = [
        db.query(EnvironmentalThreshold)
        .filter(
            EnvironmentalThreshold.is_active.is_(True),
            EnvironmentalThreshold.unit_id == unit_id,
            EnvironmentalThreshold.strain_name == strain_name,
            EnvironmentalThreshold.production_stage == stage_key,
        )
        .first(),
        db.query(EnvironmentalThreshold)
        .filter(
            EnvironmentalThreshold.is_active.is_(True),
            EnvironmentalThreshold.unit_id == unit_id,
            EnvironmentalThreshold.production_stage == stage_key,
        )
        .first(),
        db.query(EnvironmentalThreshold)
        .filter(
            EnvironmentalThreshold.is_active.is_(True),
            EnvironmentalThreshold.unit_id.is_(None),
            EnvironmentalThreshold.strain_name == strain_name,
            EnvironmentalThreshold.production_stage == stage_key,
        )
        .first(),
        db.query(EnvironmentalThreshold)
        .filter(
            EnvironmentalThreshold.is_active.is_(True),
            EnvironmentalThreshold.unit_id.is_(None),
            EnvironmentalThreshold.production_stage == stage_key,
        )
        .first(),
    ]
    for c in candidates:
        if c:
            return c
    return None


def evaluate_reading_alerts(
    db: Session,
    sensor: Sensor,
    reading: SensorReading,
    dedup_minutes: int = 30,
) -> list[Alert]:
    created_alerts: list[Alert] = []
    if not reading.is_valid:
        alert = Alert(
            unit_id=sensor.unit_id,
            sensor_id=sensor.id,
            reading_id=reading.id,
            alert_type="abnormal_reading",
            severity="warning",
            message=f"Abnormal reading flagged from {sensor.name}: {reading.validation_note}",
            recommended_action="Inspect sensor wiring, moisture protection, and calibration. Verify reading manually.",
            status="open",
            created_at=reading.recorded_at,
        )
        db.add(alert)
        created_alerts.append(alert)
        return created_alerts

    batch = None
    if reading.batch_id:
        batch = db.query(ProductionBatch).filter(ProductionBatch.id == reading.batch_id).first()
    if not batch:
        batch = get_active_batch_for_unit(db, sensor.unit_id)

    stage_key = stage_to_env_key(batch.current_stage if batch else 6)
    strain = batch.strain if batch else "Pleurotus ostreatus"
    threshold = get_applicable_threshold(db, sensor.unit_id, stage_key, strain)
    if not threshold:
        return created_alerts

    checks: list[tuple[str, float, Optional[float], Optional[float], str, str, str]] = []
    stage_label = stage_key.replace("_", " ")

    if reading.humidity_pct is not None:
        if reading.humidity_pct < threshold.humidity_min:
            diff = threshold.humidity_min - reading.humidity_pct
            sev = "critical" if diff >= 10 else "warning"
            msg = (
                f"Warning: Relative humidity ({reading.humidity_pct:.1f}%) is below the configured "
                f"{stage_label}-stage threshold ({threshold.humidity_min:.0f}–{threshold.humidity_max:.0f}%). "
                f"Check humidification, ventilation and water availability."
            )
            checks.append(("humidity_low", reading.humidity_pct, threshold.humidity_min, threshold.humidity_max, "%", sev, msg))
        elif reading.humidity_pct > threshold.humidity_max:
            diff = reading.humidity_pct - threshold.humidity_max
            sev = "critical" if diff >= 8 else "warning"
            msg = (
                f"Warning: Relative humidity ({reading.humidity_pct:.1f}%) is above the configured "
                f"{stage_label}-stage threshold ({threshold.humidity_min:.0f}–{threshold.humidity_max:.0f}%). "
                f"Increase gentle air exchange to reduce condensation and mold risk."
            )
            checks.append(("humidity_high", reading.humidity_pct, threshold.humidity_min, threshold.humidity_max, "%", sev, msg))

    if reading.temperature_c is not None:
        if reading.temperature_c > threshold.temp_max:
            diff = reading.temperature_c - threshold.temp_max
            sev = "critical" if diff >= 4 else "warning"
            msg = (
                f"Warning: Temperature ({reading.temperature_c:.1f}°C) is above the configured "
                f"{stage_label}-stage threshold ({threshold.temp_min:.0f}–{threshold.temp_max:.0f}°C). "
                f"Inspect ventilation and room conditions."
            )
            checks.append(("temperature_high", reading.temperature_c, threshold.temp_min, threshold.temp_max, "°C", sev, msg))
        elif reading.temperature_c < threshold.temp_min:
            diff = threshold.temp_min - reading.temperature_c
            sev = "critical" if diff >= 4 else "warning"
            msg = (
                f"Warning: Temperature ({reading.temperature_c:.1f}°C) is below the configured "
                f"{stage_label}-stage threshold ({threshold.temp_min:.0f}–{threshold.temp_max:.0f}°C). "
                f"Check night-time insulation and enclosure sealing."
            )
            checks.append(("temperature_low", reading.temperature_c, threshold.temp_min, threshold.temp_max, "°C", sev, msg))

    if reading.co2_ppm is not None and threshold.co2_max is not None and reading.co2_ppm > threshold.co2_max:
        diff = reading.co2_ppm - threshold.co2_max
        sev = "critical" if diff >= 400 else "warning"
        msg = (
            f"Warning: CO₂ concentration ({reading.co2_ppm:.0f} ppm) exceeds the configured "
            f"{stage_label}-stage limit ({threshold.co2_max:.0f} ppm). Increase fresh-air exchange."
        )
        checks.append(("co2_high", reading.co2_ppm, None, threshold.co2_max, "ppm", sev, msg))

    if reading.substrate_temp_c is not None:
        if threshold.substrate_temp_max is not None and reading.substrate_temp_c > threshold.substrate_temp_max:
            msg = (
                f"Warning: Substrate core temperature ({reading.substrate_temp_c:.1f}°C) exceeds "
                f"{threshold.substrate_temp_max:.0f}°C during {stage_label}. Monitor for metabolic overheating."
            )
            checks.append(("substrate_temp_high", reading.substrate_temp_c, threshold.substrate_temp_min, threshold.substrate_temp_max, "°C", "warning", msg))
        elif threshold.substrate_temp_min is not None and reading.substrate_temp_c < threshold.substrate_temp_min:
            msg = (
                f"Warning: Substrate core temperature ({reading.substrate_temp_c:.1f}°C) is below "
                f"{threshold.substrate_temp_min:.0f}°C during {stage_label}. Inspect thermal conditions."
            )
            checks.append(("substrate_temp_low", reading.substrate_temp_c, threshold.substrate_temp_min, threshold.substrate_temp_max, "°C", "warning", msg))

    rec_time = reading.recorded_at
    if rec_time.tzinfo is None:
        rec_time = rec_time.replace(tzinfo=timezone.utc)

    for alert_type, val, t_min, t_max, sym, severity, msg in checks:
        window_start = rec_time - timedelta(minutes=dedup_minutes)
        existing = (
            db.query(Alert)
            .filter(
                Alert.sensor_id == sensor.id,
                Alert.alert_type == alert_type,
                Alert.status == "open",
                Alert.created_at >= window_start,
                Alert.created_at <= rec_time + timedelta(minutes=1),
            )
            .first()
        )
        if existing:
            continue
        alert = Alert(
            unit_id=sensor.unit_id,
            sensor_id=sensor.id,
            batch_id=batch.id if batch else None,
            reading_id=reading.id,
            threshold_id=threshold.id,
            alert_type=alert_type,
            severity=severity,
            production_stage=stage_key,
            measured_value=val,
            threshold_min=t_min,
            threshold_max=t_max,
            unit_symbol=sym,
            message=msg,
            recommended_action=threshold.recommended_action,
            status="open",
            created_at=rec_time,
        )
        db.add(alert)
        created_alerts.append(alert)

    return created_alerts


def compute_sensor_online(sensor: Sensor, now: Optional[datetime] = None) -> tuple[bool, Optional[float]]:
    if not sensor.is_active:
        return False, None
    if not sensor.last_seen_at:
        return False, None
    now = now or datetime.now(timezone.utc)
    seen = sensor.last_seen_at
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=timezone.utc)
    minutes_ago = (now - seen).total_seconds() / 60.0
    return minutes_ago <= sensor.offline_threshold_min, round(minutes_ago, 1)

