from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(..., min_length=5, max_length=160)
    full_name: str = Field(..., min_length=2, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    role: str
    unit_id: Optional[int] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    unit_id: Optional[int] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6)


class ProductionUnitCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=160)
    unit_type: str = "community_unit"
    location: str
    district: str = "Hawassa Zuria"
    capacity_bags: int = 500
    lead_contact_name: Optional[str] = None
    notes: Optional[str] = None


class ProductionUnitUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    district: Optional[str] = None
    capacity_bags: Optional[int] = None
    lead_contact_name: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class SensorCreate(BaseModel):
    device_uid: str = Field(..., min_length=3, max_length=64)
    name: str = Field(..., min_length=2, max_length=160)
    unit_id: int
    sensor_type: str = "multi_sensor"
    hardware_model: str = "ESP32-WROOM-32 + SHT31 + DS18B20"
    has_co2: bool = False
    has_light: bool = False
    has_substrate_probe: bool = True
    location_label: str = "Growing Room A"
    firmware_version: str = "1.2.0"
    sampling_interval_sec: int = 300
    offline_threshold_min: int = 15


class SensorUpdate(BaseModel):
    name: Optional[str] = None
    location_label: Optional[str] = None
    is_active: Optional[bool] = None
    has_co2: Optional[bool] = None
    has_light: Optional[bool] = None
    has_substrate_probe: Optional[bool] = None
    sampling_interval_sec: Optional[int] = None
    offline_threshold_min: Optional[int] = None


class ReadingIngestItem(BaseModel):
    client_reading_id: Optional[str] = None
    recorded_at: Optional[datetime] = None
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    co2_ppm: Optional[float] = None
    substrate_temp_c: Optional[float] = None
    light_lux: Optional[float] = None
    rssi_dbm: Optional[int] = None
    battery_v: Optional[float] = None
    synced_from_offline: bool = False
    batch_id: Optional[int] = None


class BatchIngestRequest(BaseModel):
    readings: list[ReadingIngestItem] = Field(..., min_length=1, max_length=500)


class SimulateReadingRequest(BaseModel):
    sensor_id: int
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    co2_ppm: Optional[float] = None
    substrate_temp_c: Optional[float] = None
    offline_buffer_count: int = Field(default=0, ge=0, le=20)
    trigger_anomaly: bool = False


class ThresholdCreate(BaseModel):
    strain_name: str = "Pleurotus ostreatus"
    production_stage: str
    unit_id: Optional[int] = None
    temp_min: float
    temp_max: float
    humidity_min: float
    humidity_max: float
    co2_max: Optional[float] = None
    substrate_temp_min: Optional[float] = None
    substrate_temp_max: Optional[float] = None
    alert_message_template: Optional[str] = None
    recommended_action: str


class ThresholdUpdate(BaseModel):
    temp_min: Optional[float] = None
    temp_max: Optional[float] = None
    humidity_min: Optional[float] = None
    humidity_max: Optional[float] = None
    co2_max: Optional[float] = None
    substrate_temp_min: Optional[float] = None
    substrate_temp_max: Optional[float] = None
    recommended_action: Optional[str] = None
    is_active: Optional[bool] = None


class AlertActionRequest(BaseModel):
    note: Optional[str] = None


class WasteSourceCreate(BaseModel):
    code: str
    name: str
    source_type: str = "coffee_washing_station"
    location: str
    contact_ref: Optional[str] = None
    notes: Optional[str] = None


class FormulationIngredient(BaseModel):
    ingredient: str
    qty_kg: float = Field(..., ge=0)
    category: str = "coffee_waste"


class FormulationCreate(BaseModel):
    code: str
    name: str
    description: Optional[str] = None
    target_moisture_pct: float = 65.0
    ingredients: list[FormulationIngredient] = Field(..., min_length=1)
    is_illustrative: bool = False
    notes: Optional[str] = None


class SubstrateBatchCreate(BaseModel):
    batch_code: Optional[str] = None
    unit_id: int
    formulation_id: Optional[int] = None
    preparation_date: date
    coffee_waste_kg: float = Field(default=0.0, ge=0)
    other_residue_kg: float = Field(default=0.0, ge=0)
    supplement_kg: float = Field(default=0.0, ge=0)
    total_wet_kg: Optional[float] = Field(default=None, ge=0)
    processing_method: str = "Soaking, chopping, steam pasteurization"
    pasteurization_status: str = "completed"
    moisture_pct: Optional[float] = Field(default=None, ge=0, le=100)
    quantity_rejected_kg: float = Field(default=0.0, ge=0)
    storage_condition: Optional[str] = None
    notes: Optional[str] = None


class WasteCollectionCreate(BaseModel):
    record_code: Optional[str] = None
    unit_id: int
    waste_source_id: Optional[int] = None
    substrate_batch_id: Optional[int] = None
    waste_type: str
    collection_date: date
    quantity_kg: float = Field(..., gt=0)
    quantity_used_kg: float = Field(default=0.0, ge=0)
    quantity_rejected_kg: float = Field(default=0.0, ge=0)
    moisture_condition: str = "dry"
    moisture_pct: Optional[float] = Field(default=None, ge=0, le=100)
    supplier_label: str
    processing_method: str = "Drying & chopping"
    storage_condition: str = "Dry elevated sacks"
    storage_location: Optional[str] = None
    notes: Optional[str] = None


class WasteCollectionUpdate(BaseModel):
    quantity_used_kg: Optional[float] = Field(default=None, ge=0)
    quantity_rejected_kg: Optional[float] = Field(default=None, ge=0)
    substrate_batch_id: Optional[int] = None
    storage_condition: Optional[str] = None
    notes: Optional[str] = None


class ProductionBatchCreate(BaseModel):
    batch_code: Optional[str] = None
    unit_id: int
    species: str = "Oyster mushroom (Pleurotus)"
    strain: str = "Pleurotus ostreatus"
    substrate_batch_id: Optional[int] = None
    formulation_id: Optional[int] = None
    spawn_source: str = "ECUSTA-HLI Mycology Lab"
    spawn_quantity_kg: float = Field(default=5.0, ge=0)
    substrate_dry_kg: float = Field(..., gt=0)
    total_bags: int = Field(default=100, gt=0)
    current_stage: int = Field(default=1, ge=1, le=9)
    waste_collection_date: Optional[date] = None
    substrate_prep_date: Optional[date] = None
    inoculation_date: Optional[date] = None
    notes: Optional[str] = None


class ProductionBatchUpdate(BaseModel):
    current_stage: Optional[int] = Field(default=None, ge=1, le=9)
    status: Optional[str] = None
    pasteurization_date: Optional[date] = None
    inoculation_date: Optional[date] = None
    incubation_start_date: Optional[date] = None
    incubation_end_date: Optional[date] = None
    fruiting_start_date: Optional[date] = None
    expected_harvest_date: Optional[date] = None
    completion_date: Optional[date] = None
    stage_note: Optional[str] = None
    notes: Optional[str] = None


class HarvestCreate(BaseModel):
    batch_id: int
    harvest_date: date
    flush_number: int = Field(default=1, ge=1)
    fresh_yield_kg: float = Field(..., gt=0)
    quality_grade: str = "A"
    bags_harvested: Optional[int] = Field(default=None, ge=0)
    notes: Optional[str] = None


class ContaminationCreate(BaseModel):
    batch_id: int
    record_date: date
    record_type: str = "contamination"
    contaminant_or_cause: str
    affected_bags: int = Field(default=0, ge=0)
    loss_kg: float = Field(default=0.0, ge=0)
    severity: str = "medium"
    action_taken: Optional[str] = None
    notes: Optional[str] = None


class SpentSubstrateCreate(BaseModel):
    batch_id: int
    quantity_generated_kg: float = Field(..., gt=0)
    collection_date: date
    storage_method: str = "Covered aerobic compost pit"
    composting_method: Optional[str] = None
    reuse_destination: Optional[str] = None
    notes: Optional[str] = None


class SpentSubstrateUpdate(BaseModel):
    quality_status: Optional[str] = None  # pending_assessment | approved | quarantined | rejected
    ph_value: Optional[float] = Field(default=None, ge=0, le=14)
    moisture_pct: Optional[float] = Field(default=None, ge=0, le=100)
    maturity_visual_ok: Optional[bool] = None
    quality_notes: Optional[str] = None
    reuse_destination: Optional[str] = None
    quantity_reused_kg: Optional[float] = Field(default=None, ge=0)
    quantity_discarded_kg: Optional[float] = Field(default=None, ge=0)
    final_status: Optional[str] = None
    notes: Optional[str] = None


class SaleCreate(BaseModel):
    batch_id: Optional[int] = None
    unit_id: int
    product_name: str = "Fresh Oyster Mushroom"
    product_type: str = "fresh_oyster"
    sale_date: date
    harvest_qty_ref_kg: Optional[float] = Field(default=None, ge=0)
    quantity_sold_kg: float = Field(..., gt=0)
    quantity_retained_kg: float = Field(default=0.0, ge=0)
    quantity_spoiled_kg: float = Field(default=0.0, ge=0)
    unit_price_etb: float = Field(..., gt=0)
    buyer_name: str
    buyer_type: str = "local_market"
    notes: Optional[str] = None


class ExpenseCreate(BaseModel):
    batch_id: Optional[int] = None
    unit_id: int
    expense_date: date
    category: str
    cost_type: str = "variable"
    description: str
    amount_etb: float = Field(..., gt=0)
    receipt_ref: Optional[str] = None


class TrainingCreate(BaseModel):
    unit_id: int
    title: str
    session_date: date
    topic: str
    facilitator: str
    women_count: int = Field(default=0, ge=0)
    youth_count: int = Field(default=0, ge=0)
    men_count: int = Field(default=0, ge=0)
    location: str
    notes: Optional[str] = None


class BaselineCreate(BaseModel):
    unit_id: Optional[int] = None
    baseline_date: date
    unmanaged_waste_kg_per_month: float = Field(..., ge=0)
    evidence_source: str
    verified: bool = False
    notes: Optional[str] = None


class ReportGenerateRequest(BaseModel):
    report_type: str = "monthly"  # monthly | quarterly | annual | custom
    title: Optional[str] = None
    period_start: date
    period_end: date
    unit_id: Optional[int] = None


class BECalcRequest(BaseModel):
    fresh_yield_kg: float = Field(..., ge=0)
    dry_substrate_kg: float = Field(..., gt=0)
    metadata: Optional[dict[str, Any]] = None

