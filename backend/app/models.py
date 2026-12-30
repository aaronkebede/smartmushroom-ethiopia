from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


PRODUCTION_STAGES = [
    (1, "Waste collection"),
    (2, "Substrate preparation"),
    (3, "Pasteurization or validated treatment"),
    (4, "Inoculation"),
    (5, "Incubation"),
    (6, "Fruiting"),
    (7, "Harvesting"),
    (8, "Post-harvest handling"),
    (9, "Spent substrate collection and reuse"),
]
STAGE_NAMES = {num: name for num, name in PRODUCTION_STAGES}


def stage_to_env_key(stage_num: int | None) -> str:
    if stage_num in (5,):
        return "incubation"
    if stage_num in (6, 7):
        return "fruiting"
    if stage_num in (8, 9):
        return "post_harvest"
    return "incubation"


class ProductionUnit(Base):
    __tablename__ = "production_units"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    unit_type = Column(String(40), nullable=False, default="community_unit")  # demo_center | community_unit
    location = Column(String(160), nullable=False)
    district = Column(String(100), nullable=False, default="Hawassa Zuria")
    capacity_bags = Column(Integer, default=500)
    lead_contact_name = Column(String(120), nullable=True)
    status = Column(String(30), nullable=False, default="active")  # active | inactive
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    users = relationship("User", back_populates="unit")
    sensors = relationship("Sensor", back_populates="unit")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(160), unique=True, nullable=False, index=True)
    full_name = Column(String(160), nullable=False)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(40), nullable=False, index=True)
    # admin | project_manager | technical_officer | iot_officer | community_leader | data_entry | viewer
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    unit = relationship("ProductionUnit", back_populates="users")


class Sensor(Base):
    __tablename__ = "sensors"

    id = Column(Integer, primary_key=True, index=True)
    device_uid = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    sensor_type = Column(String(40), nullable=False, default="multi_sensor")  # room_env | substrate_probe | multi_sensor
    hardware_model = Column(String(160), nullable=False, default="ESP32-WROOM-32 + SHT31 + DS18B20")
    has_co2 = Column(Boolean, default=False, nullable=False)
    has_light = Column(Boolean, default=False, nullable=False)
    has_substrate_probe = Column(Boolean, default=True, nullable=False)
    location_label = Column(String(120), nullable=False, default="Growing Room A")
    api_key_hash = Column(String(256), nullable=False)
    api_key_prefix = Column(String(16), nullable=False)
    firmware_version = Column(String(32), default="1.0.0")
    sampling_interval_sec = Column(Integer, default=300, nullable=False)
    offline_threshold_min = Column(Integer, default=15, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_seen_at = Column(DateTime(timezone=True), nullable=True)
    last_buffered_sync_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    unit = relationship("ProductionUnit", back_populates="sensors")
    readings = relationship("SensorReading", back_populates="sensor", cascade="all, delete-orphan")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        Index("ix_sensor_readings_unit_time", "unit_id", "recorded_at"),
        Index("ix_sensor_readings_sensor_time", "sensor_id", "recorded_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_reading_id = Column(String(96), unique=True, nullable=True, index=True)
    sensor_id = Column(Integer, ForeignKey("sensors.id", ondelete="CASCADE"), nullable=False)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False)
    batch_id = Column(Integer, ForeignKey("production_batches.id", ondelete="SET NULL"), nullable=True)
    recorded_at = Column(DateTime(timezone=True), nullable=False, index=True)
    received_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    synced_from_offline = Column(Boolean, default=False, nullable=False)
    temperature_c = Column(Float, nullable=True)
    humidity_pct = Column(Float, nullable=True)
    co2_ppm = Column(Float, nullable=True)
    substrate_temp_c = Column(Float, nullable=True)
    light_lux = Column(Float, nullable=True)
    rssi_dbm = Column(Integer, nullable=True)
    battery_v = Column(Float, nullable=True)
    is_valid = Column(Boolean, default=True, nullable=False)
    validation_note = Column(String(240), nullable=True)

    sensor = relationship("Sensor", back_populates="readings")


class EnvironmentalThreshold(Base):
    __tablename__ = "environmental_thresholds"
    __table_args__ = (
        UniqueConstraint("strain_name", "production_stage", "unit_id", name="uq_threshold_strain_stage_unit"),
    )

    id = Column(Integer, primary_key=True, index=True)
    strain_name = Column(String(120), nullable=False, default="Pleurotus ostreatus")
    production_stage = Column(String(40), nullable=False)  # incubation | pinning | fruiting | post_harvest
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=True)
    temp_min = Column(Float, nullable=False)
    temp_max = Column(Float, nullable=False)
    humidity_min = Column(Float, nullable=False)
    humidity_max = Column(Float, nullable=False)
    co2_max = Column(Float, nullable=True)
    substrate_temp_min = Column(Float, nullable=True)
    substrate_temp_max = Column(Float, nullable=True)
    alert_message_template = Column(Text, nullable=True)
    recommended_action = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    updated_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class WasteSource(Base):
    __tablename__ = "waste_sources"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    source_type = Column(String(60), nullable=False, default="coffee_washing_station")
    # coffee_washing_station | coffee_huller | cooperative_mill | maize_farm | other
    location = Column(String(160), nullable=False)
    contact_ref = Column(String(120), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class SubstrateFormulation(Base):
    __tablename__ = "substrate_formulations"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    description = Column(Text, nullable=True)
    coffee_waste_pct = Column(Float, default=0.0, nullable=False)
    maize_residue_pct = Column(Float, default=0.0, nullable=False)
    supplement_pct = Column(Float, default=0.0, nullable=False)
    other_pct = Column(Float, default=0.0, nullable=False)
    target_moisture_pct = Column(Float, default=65.0, nullable=False)
    total_dry_kg_ref = Column(Float, default=100.0, nullable=False)
    ingredients_json = Column(JSON, nullable=False, default=list)
    is_illustrative = Column(Boolean, default=True, nullable=False)
    notes = Column(Text, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class SubstrateBatch(Base):
    __tablename__ = "substrate_batches"

    id = Column(Integer, primary_key=True, index=True)
    batch_code = Column(String(48), unique=True, nullable=False, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    formulation_id = Column(Integer, ForeignKey("substrate_formulations.id", ondelete="SET NULL"), nullable=True)
    preparation_date = Column(Date, nullable=False)
    coffee_waste_kg = Column(Float, default=0.0, nullable=False)
    other_residue_kg = Column(Float, default=0.0, nullable=False)
    supplement_kg = Column(Float, default=0.0, nullable=False)
    total_dry_kg = Column(Float, nullable=False)
    total_wet_kg = Column(Float, nullable=True)
    processing_method = Column(String(160), nullable=False, default="Soaking, chopping, steam pasteurization")
    pasteurization_status = Column(String(40), nullable=False, default="completed")
    moisture_pct = Column(Float, nullable=True)
    quantity_used_kg = Column(Float, default=0.0, nullable=False)
    quantity_remaining_kg = Column(Float, default=0.0, nullable=False)
    quantity_rejected_kg = Column(Float, default=0.0, nullable=False)
    storage_condition = Column(String(160), nullable=True)
    notes = Column(Text, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    formulation = relationship("SubstrateFormulation")
    unit = relationship("ProductionUnit")


class WasteCollection(Base):
    __tablename__ = "waste_collection"

    id = Column(Integer, primary_key=True, index=True)
    record_code = Column(String(48), unique=True, nullable=False, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    waste_source_id = Column(Integer, ForeignKey("waste_sources.id", ondelete="SET NULL"), nullable=True)
    substrate_batch_id = Column(Integer, ForeignKey("substrate_batches.id", ondelete="SET NULL"), nullable=True)
    waste_type = Column(String(40), nullable=False, index=True)
    # coffee_husk | coffee_parchment | coffee_pulp | maize_residue | enset_residue | other
    collection_date = Column(Date, nullable=False, index=True)
    quantity_kg = Column(Float, nullable=False)
    quantity_used_kg = Column(Float, default=0.0, nullable=False)
    quantity_rejected_kg = Column(Float, default=0.0, nullable=False)
    moisture_condition = Column(String(40), nullable=False, default="dry")  # dry | moist | wet | measured
    moisture_pct = Column(Float, nullable=True)
    supplier_label = Column(String(160), nullable=False)
    processing_method = Column(String(160), nullable=False, default="Drying & chopping")
    storage_condition = Column(String(160), nullable=False, default="Dry elevated sacks, covered shed")
    storage_location = Column(String(120), nullable=True)
    notes = Column(Text, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    waste_source = relationship("WasteSource")
    unit = relationship("ProductionUnit")
    substrate_batch = relationship("SubstrateBatch")


class ProductionBatch(Base):
    __tablename__ = "production_batches"

    id = Column(Integer, primary_key=True, index=True)
    batch_code = Column(String(48), unique=True, nullable=False, index=True)  # e.g. SM-2027-001
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    species = Column(String(120), nullable=False, default="Oyster mushroom (Pleurotus)")
    strain = Column(String(120), nullable=False, default="Pleurotus ostreatus")
    substrate_batch_id = Column(Integer, ForeignKey("substrate_batches.id", ondelete="SET NULL"), nullable=True)
    formulation_id = Column(Integer, ForeignKey("substrate_formulations.id", ondelete="SET NULL"), nullable=True)
    spawn_source = Column(String(160), nullable=False, default="ECUSTA-HLI Mycology Lab")
    spawn_quantity_kg = Column(Float, nullable=False, default=5.0)
    substrate_dry_kg = Column(Float, nullable=False, default=100.0)
    total_bags = Column(Integer, nullable=False, default=100)
    current_stage = Column(Integer, nullable=False, default=1)  # 1..9
    status = Column(String(32), nullable=False, default="active")  # active | completed | terminated
    waste_collection_date = Column(Date, nullable=True)
    substrate_prep_date = Column(Date, nullable=True)
    pasteurization_date = Column(Date, nullable=True)
    inoculation_date = Column(Date, nullable=True)
    incubation_start_date = Column(Date, nullable=True)
    incubation_end_date = Column(Date, nullable=True)
    fruiting_start_date = Column(Date, nullable=True)
    expected_harvest_date = Column(Date, nullable=True)
    completion_date = Column(Date, nullable=True)
    notes = Column(Text, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    unit = relationship("ProductionUnit")
    substrate_batch = relationship("SubstrateBatch")
    formulation = relationship("SubstrateFormulation")
    harvests = relationship("HarvestRecord", back_populates="batch", cascade="all, delete-orphan")
    contaminations = relationship("ContaminationRecord", back_populates="batch", cascade="all, delete-orphan")
    stage_events = relationship("BatchStageEvent", back_populates="batch", cascade="all, delete-orphan")
    spent_records = relationship("SpentSubstrate", back_populates="batch", cascade="all, delete-orphan")


class BatchStageEvent(Base):
    __tablename__ = "batch_stage_events"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("production_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_number = Column(Integer, nullable=False)
    stage_name = Column(String(120), nullable=False)
    entered_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    notes = Column(Text, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    batch = relationship("ProductionBatch", back_populates="stage_events")


class HarvestRecord(Base):
    __tablename__ = "harvest_records"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("production_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    harvest_date = Column(Date, nullable=False, index=True)
    flush_number = Column(Integer, default=1, nullable=False)
    fresh_yield_kg = Column(Float, nullable=False)
    quality_grade = Column(String(16), default="A", nullable=False)
    bags_harvested = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    batch = relationship("ProductionBatch", back_populates="harvests")


class ContaminationRecord(Base):
    __tablename__ = "contamination_records"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("production_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    record_date = Column(Date, nullable=False, index=True)
    record_type = Column(String(32), nullable=False, default="contamination")  # contamination | loss
    contaminant_or_cause = Column(String(160), nullable=False)
    affected_bags = Column(Integer, default=0, nullable=False)
    loss_kg = Column(Float, default=0.0, nullable=False)
    severity = Column(String(24), default="medium", nullable=False)  # low | medium | high
    action_taken = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    batch = relationship("ProductionBatch", back_populates="contaminations")


class SpentSubstrate(Base):
    __tablename__ = "spent_substrate"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("production_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity_generated_kg = Column(Float, nullable=False)
    collection_date = Column(Date, nullable=False, index=True)
    storage_method = Column(String(160), nullable=False, default="Covered aerobic compost pit")
    composting_method = Column(String(160), nullable=True)
    reuse_destination = Column(String(160), nullable=True)
    # Quality & maturity assessment (mandatory before agricultural application)
    quality_status = Column(String(40), nullable=False, default="pending_assessment")
    # pending_assessment | approved | quarantined | rejected
    ph_value = Column(Float, nullable=True)
    moisture_pct = Column(Float, nullable=True)
    maturity_visual_ok = Column(Boolean, nullable=True)
    quality_assessor = Column(String(120), nullable=True)
    quality_assessed_at = Column(DateTime(timezone=True), nullable=True)
    quality_notes = Column(Text, nullable=True)
    quantity_reused_kg = Column(Float, default=0.0, nullable=False)
    quantity_discarded_kg = Column(Float, default=0.0, nullable=False)
    final_status = Column(String(40), nullable=False, default="pending_assessment")
    # collected | composting | pending_assessment | approved_for_reuse | reused | quarantined | discarded
    notes = Column(Text, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    batch = relationship("ProductionBatch", back_populates="spent_records")
    unit = relationship("ProductionUnit")


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)
    sale_code = Column(String(48), unique=True, nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("production_batches.id", ondelete="SET NULL"), nullable=True, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    product_name = Column(String(160), nullable=False, default="Fresh Oyster Mushroom")
    product_type = Column(String(48), nullable=False, default="fresh_oyster")
    sale_date = Column(Date, nullable=False, index=True)
    harvest_qty_ref_kg = Column(Float, nullable=True)
    quantity_sold_kg = Column(Float, nullable=False)
    quantity_retained_kg = Column(Float, default=0.0, nullable=False)
    quantity_spoiled_kg = Column(Float, default=0.0, nullable=False)
    unit_price_etb = Column(Float, nullable=False)
    revenue_etb = Column(Float, nullable=False)
    buyer_name = Column(String(160), nullable=False)
    buyer_type = Column(String(64), default="local_market", nullable=False)
    notes = Column(Text, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    unit = relationship("ProductionUnit")


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    expense_code = Column(String(48), unique=True, nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("production_batches.id", ondelete="SET NULL"), nullable=True, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    expense_date = Column(Date, nullable=False, index=True)
    category = Column(String(48), nullable=False, index=True)
    # substrate_collection | spawn | pasteurization_fuel | water_utilities | labor | packaging_transport | equipment_maintenance | other
    cost_type = Column(String(24), nullable=False, default="variable")  # variable | fixed
    description = Column(String(240), nullable=False)
    amount_etb = Column(Float, nullable=False)
    receipt_ref = Column(String(80), nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    unit = relationship("ProductionUnit")


class Training(Base):
    __tablename__ = "training"

    id = Column(Integer, primary_key=True, index=True)
    session_code = Column(String(48), unique=True, nullable=False, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    session_date = Column(Date, nullable=False, index=True)
    topic = Column(String(160), nullable=False)
    facilitator = Column(String(120), nullable=False)
    women_count = Column(Integer, default=0, nullable=False)
    youth_count = Column(Integer, default=0, nullable=False)
    men_count = Column(Integer, default=0, nullable=False)
    total_participants = Column(Integer, default=0, nullable=False)
    location = Column(String(160), nullable=False)
    notes = Column(Text, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    unit = relationship("ProductionUnit")


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_status_created", "status", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="CASCADE"), nullable=False, index=True)
    sensor_id = Column(Integer, ForeignKey("sensors.id", ondelete="SET NULL"), nullable=True)
    batch_id = Column(Integer, ForeignKey("production_batches.id", ondelete="SET NULL"), nullable=True)
    reading_id = Column(Integer, ForeignKey("sensor_readings.id", ondelete="SET NULL"), nullable=True)
    threshold_id = Column(Integer, ForeignKey("environmental_thresholds.id", ondelete="SET NULL"), nullable=True)
    alert_type = Column(String(48), nullable=False)
    severity = Column(String(24), nullable=False, default="warning")  # warning | critical | info
    production_stage = Column(String(48), nullable=True)
    measured_value = Column(Float, nullable=True)
    threshold_min = Column(Float, nullable=True)
    threshold_max = Column(Float, nullable=True)
    unit_symbol = Column(String(16), nullable=True)
    message = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    status = Column(String(24), nullable=False, default="open")  # open | acknowledged | resolved
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    acknowledged_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolution_note = Column(Text, nullable=True)

    unit = relationship("ProductionUnit")
    sensor = relationship("Sensor")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    report_code = Column(String(48), unique=True, nullable=False, index=True)
    report_type = Column(String(32), nullable=False)  # monthly | quarterly | annual | custom
    title = Column(String(200), nullable=False)
    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="SET NULL"), nullable=True)
    summary_json = Column(JSON, nullable=False, default=dict)
    generated_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class WasteBaseline(Base):
    __tablename__ = "waste_baselines"

    id = Column(Integer, primary_key=True, index=True)
    unit_id = Column(Integer, ForeignKey("production_units.id", ondelete="SET NULL"), nullable=True)
    baseline_date = Column(Date, nullable=False)
    unmanaged_waste_kg_per_month = Column(Float, nullable=False, default=0.0)
    evidence_source = Column(String(240), nullable=False)
    verified = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)
    updated_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    username = Column(String(64), nullable=True)
    role = Column(String(40), nullable=True)
    action = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(64), nullable=False, index=True)
    entity_id = Column(String(64), nullable=True)
    unit_id = Column(Integer, nullable=True)
    details_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class SystemMeta(Base):
    __tablename__ = "system_meta"

    key = Column(String(80), primary_key=True)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
