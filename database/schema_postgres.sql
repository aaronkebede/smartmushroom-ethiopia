-- SmartMushroom-Ethiopia (SCBM-PMS) — PostgreSQL 15+ Relational Schema
-- ECUSTA-HLI / GEF SGP OP8 Prototype
-- Note: SQLAlchemy also creates these tables automatically on startup.

CREATE TABLE production_units (
  id SERIAL PRIMARY KEY,
  code VARCHAR(40) UNIQUE NOT NULL,
  name VARCHAR(160) NOT NULL,
  unit_type VARCHAR(40) NOT NULL DEFAULT 'community_unit',
  location VARCHAR(160) NOT NULL,
  district VARCHAR(100) NOT NULL DEFAULT 'Hawassa Zuria',
  capacity_bags INTEGER DEFAULT 500,
  lead_contact_name VARCHAR(120),
  status VARCHAR(30) NOT NULL DEFAULT 'active',
  notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE users (
  id SERIAL PRIMARY KEY,
  username VARCHAR(64) UNIQUE NOT NULL,
  email VARCHAR(160) UNIQUE NOT NULL,
  full_name VARCHAR(160) NOT NULL,
  password_hash VARCHAR(256) NOT NULL,
  role VARCHAR(40) NOT NULL, -- admin|project_manager|technical_officer|iot_officer|community_leader|data_entry|viewer
  unit_id INTEGER REFERENCES production_units(id) ON DELETE SET NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  last_login_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE sensors (
  id SERIAL PRIMARY KEY,
  device_uid VARCHAR(64) UNIQUE NOT NULL,
  name VARCHAR(160) NOT NULL,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  sensor_type VARCHAR(40) NOT NULL DEFAULT 'multi_sensor',
  hardware_model VARCHAR(160) NOT NULL,
  has_co2 BOOLEAN NOT NULL DEFAULT FALSE,
  has_light BOOLEAN NOT NULL DEFAULT FALSE,
  has_substrate_probe BOOLEAN NOT NULL DEFAULT TRUE,
  location_label VARCHAR(120) NOT NULL,
  api_key_hash VARCHAR(256) NOT NULL,
  api_key_prefix VARCHAR(16) NOT NULL,
  firmware_version VARCHAR(32) DEFAULT '1.2.0',
  sampling_interval_sec INTEGER NOT NULL DEFAULT 300,
  offline_threshold_min INTEGER NOT NULL DEFAULT 15,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  last_seen_at TIMESTAMPTZ,
  last_buffered_sync_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE environmental_thresholds (
  id SERIAL PRIMARY KEY,
  strain_name VARCHAR(120) NOT NULL DEFAULT 'Pleurotus ostreatus',
  production_stage VARCHAR(40) NOT NULL, -- incubation|pinning|fruiting|post_harvest
  unit_id INTEGER REFERENCES production_units(id) ON DELETE CASCADE,
  temp_min DOUBLE PRECISION NOT NULL,
  temp_max DOUBLE PRECISION NOT NULL,
  humidity_min DOUBLE PRECISION NOT NULL,
  humidity_max DOUBLE PRECISION NOT NULL,
  co2_max DOUBLE PRECISION,
  substrate_temp_min DOUBLE PRECISION,
  substrate_temp_max DOUBLE PRECISION,
  alert_message_template TEXT,
  recommended_action TEXT NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  updated_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT uq_threshold_strain_stage_unit UNIQUE (strain_name, production_stage, unit_id)
);

CREATE TABLE waste_sources (
  id SERIAL PRIMARY KEY,
  code VARCHAR(40) UNIQUE NOT NULL,
  name VARCHAR(160) NOT NULL,
  source_type VARCHAR(60) NOT NULL DEFAULT 'coffee_washing_station',
  location VARCHAR(160) NOT NULL,
  contact_ref VARCHAR(120),
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE substrate_formulations (
  id SERIAL PRIMARY KEY,
  code VARCHAR(40) UNIQUE NOT NULL,
  name VARCHAR(160) NOT NULL,
  description TEXT,
  coffee_waste_pct DOUBLE PRECISION NOT NULL DEFAULT 0,
  maize_residue_pct DOUBLE PRECISION NOT NULL DEFAULT 0,
  supplement_pct DOUBLE PRECISION NOT NULL DEFAULT 0,
  other_pct DOUBLE PRECISION NOT NULL DEFAULT 0,
  target_moisture_pct DOUBLE PRECISION NOT NULL DEFAULT 65,
  total_dry_kg_ref DOUBLE PRECISION NOT NULL DEFAULT 100,
  ingredients_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_illustrative BOOLEAN NOT NULL DEFAULT TRUE,
  notes TEXT,
  created_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE substrate_batches (
  id SERIAL PRIMARY KEY,
  batch_code VARCHAR(48) UNIQUE NOT NULL,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  formulation_id INTEGER REFERENCES substrate_formulations(id) ON DELETE SET NULL,
  preparation_date DATE NOT NULL,
  coffee_waste_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  other_residue_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  supplement_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  total_dry_kg DOUBLE PRECISION NOT NULL,
  total_wet_kg DOUBLE PRECISION,
  processing_method VARCHAR(160) NOT NULL,
  pasteurization_status VARCHAR(40) NOT NULL DEFAULT 'completed',
  moisture_pct DOUBLE PRECISION,
  quantity_used_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  quantity_remaining_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  quantity_rejected_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  storage_condition VARCHAR(160),
  notes TEXT,
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE waste_collection (
  id SERIAL PRIMARY KEY,
  record_code VARCHAR(48) UNIQUE NOT NULL,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  waste_source_id INTEGER REFERENCES waste_sources(id) ON DELETE SET NULL,
  substrate_batch_id INTEGER REFERENCES substrate_batches(id) ON DELETE SET NULL,
  waste_type VARCHAR(40) NOT NULL,
  collection_date DATE NOT NULL,
  quantity_kg DOUBLE PRECISION NOT NULL,
  quantity_used_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  quantity_rejected_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  moisture_condition VARCHAR(40) NOT NULL DEFAULT 'dry',
  moisture_pct DOUBLE PRECISION,
  supplier_label VARCHAR(160) NOT NULL,
  processing_method VARCHAR(160) NOT NULL,
  storage_condition VARCHAR(160) NOT NULL,
  storage_location VARCHAR(120),
  notes TEXT,
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE production_batches (
  id SERIAL PRIMARY KEY,
  batch_code VARCHAR(48) UNIQUE NOT NULL,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  species VARCHAR(120) NOT NULL,
  strain VARCHAR(120) NOT NULL,
  substrate_batch_id INTEGER REFERENCES substrate_batches(id) ON DELETE SET NULL,
  formulation_id INTEGER REFERENCES substrate_formulations(id) ON DELETE SET NULL,
  spawn_source VARCHAR(160) NOT NULL,
  spawn_quantity_kg DOUBLE PRECISION NOT NULL,
  substrate_dry_kg DOUBLE PRECISION NOT NULL,
  total_bags INTEGER NOT NULL,
  current_stage INTEGER NOT NULL DEFAULT 1 CHECK (current_stage BETWEEN 1 AND 9),
  status VARCHAR(32) NOT NULL DEFAULT 'active',
  waste_collection_date DATE,
  substrate_prep_date DATE,
  pasteurization_date DATE,
  inoculation_date DATE,
  incubation_start_date DATE,
  incubation_end_date DATE,
  fruiting_start_date DATE,
  expected_harvest_date DATE,
  completion_date DATE,
  notes TEXT,
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE sensor_readings (
  id SERIAL PRIMARY KEY,
  client_reading_id VARCHAR(96) UNIQUE,
  sensor_id INTEGER NOT NULL REFERENCES sensors(id) ON DELETE CASCADE,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  batch_id INTEGER REFERENCES production_batches(id) ON DELETE SET NULL,
  recorded_at TIMESTAMPTZ NOT NULL,
  received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  synced_from_offline BOOLEAN NOT NULL DEFAULT FALSE,
  temperature_c DOUBLE PRECISION,
  humidity_pct DOUBLE PRECISION,
  co2_ppm DOUBLE PRECISION,
  substrate_temp_c DOUBLE PRECISION,
  light_lux DOUBLE PRECISION,
  rssi_dbm INTEGER,
  battery_v DOUBLE PRECISION,
  is_valid BOOLEAN NOT NULL DEFAULT TRUE,
  validation_note VARCHAR(240)
);
CREATE INDEX ix_sensor_readings_unit_time ON sensor_readings (unit_id, recorded_at);
CREATE INDEX ix_sensor_readings_sensor_time ON sensor_readings (sensor_id, recorded_at);

CREATE TABLE batch_stage_events (
  id SERIAL PRIMARY KEY,
  batch_id INTEGER NOT NULL REFERENCES production_batches(id) ON DELETE CASCADE,
  stage_number INTEGER NOT NULL,
  stage_name VARCHAR(120) NOT NULL,
  entered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  notes TEXT,
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE harvest_records (
  id SERIAL PRIMARY KEY,
  batch_id INTEGER NOT NULL REFERENCES production_batches(id) ON DELETE CASCADE,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  harvest_date DATE NOT NULL,
  flush_number INTEGER NOT NULL DEFAULT 1,
  fresh_yield_kg DOUBLE PRECISION NOT NULL,
  quality_grade VARCHAR(16) NOT NULL DEFAULT 'A',
  bags_harvested INTEGER,
  notes TEXT,
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE contamination_records (
  id SERIAL PRIMARY KEY,
  batch_id INTEGER NOT NULL REFERENCES production_batches(id) ON DELETE CASCADE,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  record_date DATE NOT NULL,
  record_type VARCHAR(32) NOT NULL DEFAULT 'contamination',
  contaminant_or_cause VARCHAR(160) NOT NULL,
  affected_bags INTEGER NOT NULL DEFAULT 0,
  loss_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  severity VARCHAR(24) NOT NULL DEFAULT 'medium',
  action_taken TEXT,
  notes TEXT,
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE spent_substrate (
  id SERIAL PRIMARY KEY,
  batch_id INTEGER NOT NULL REFERENCES production_batches(id) ON DELETE CASCADE,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  quantity_generated_kg DOUBLE PRECISION NOT NULL,
  collection_date DATE NOT NULL,
  storage_method VARCHAR(160) NOT NULL,
  composting_method VARCHAR(160),
  reuse_destination VARCHAR(160),
  quality_status VARCHAR(40) NOT NULL DEFAULT 'pending_assessment',
  ph_value DOUBLE PRECISION,
  moisture_pct DOUBLE PRECISION,
  maturity_visual_ok BOOLEAN,
  quality_assessor VARCHAR(120),
  quality_assessed_at TIMESTAMPTZ,
  quality_notes TEXT,
  quantity_reused_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  quantity_discarded_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  final_status VARCHAR(40) NOT NULL DEFAULT 'pending_assessment',
  notes TEXT,
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE sales (
  id SERIAL PRIMARY KEY,
  sale_code VARCHAR(48) UNIQUE NOT NULL,
  batch_id INTEGER REFERENCES production_batches(id) ON DELETE SET NULL,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  product_name VARCHAR(160) NOT NULL,
  product_type VARCHAR(48) NOT NULL DEFAULT 'fresh_oyster',
  sale_date DATE NOT NULL,
  harvest_qty_ref_kg DOUBLE PRECISION,
  quantity_sold_kg DOUBLE PRECISION NOT NULL,
  quantity_retained_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  quantity_spoiled_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
  unit_price_etb DOUBLE PRECISION NOT NULL,
  revenue_etb DOUBLE PRECISION NOT NULL,
  buyer_name VARCHAR(160) NOT NULL,
  buyer_type VARCHAR(64) NOT NULL DEFAULT 'local_market',
  notes TEXT,
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE expenses (
  id SERIAL PRIMARY KEY,
  expense_code VARCHAR(48) UNIQUE NOT NULL,
  batch_id INTEGER REFERENCES production_batches(id) ON DELETE SET NULL,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  expense_date DATE NOT NULL,
  category VARCHAR(48) NOT NULL,
  cost_type VARCHAR(24) NOT NULL DEFAULT 'variable',
  description VARCHAR(240) NOT NULL,
  amount_etb DOUBLE PRECISION NOT NULL,
  receipt_ref VARCHAR(80),
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE training (
  id SERIAL PRIMARY KEY,
  session_code VARCHAR(48) UNIQUE NOT NULL,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  title VARCHAR(200) NOT NULL,
  session_date DATE NOT NULL,
  topic VARCHAR(160) NOT NULL,
  facilitator VARCHAR(120) NOT NULL,
  women_count INTEGER NOT NULL DEFAULT 0,
  youth_count INTEGER NOT NULL DEFAULT 0,
  men_count INTEGER NOT NULL DEFAULT 0,
  total_participants INTEGER NOT NULL DEFAULT 0,
  location VARCHAR(160) NOT NULL,
  notes TEXT,
  recorded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE alerts (
  id SERIAL PRIMARY KEY,
  unit_id INTEGER NOT NULL REFERENCES production_units(id) ON DELETE CASCADE,
  sensor_id INTEGER REFERENCES sensors(id) ON DELETE SET NULL,
  batch_id INTEGER REFERENCES production_batches(id) ON DELETE SET NULL,
  reading_id INTEGER REFERENCES sensor_readings(id) ON DELETE SET NULL,
  threshold_id INTEGER REFERENCES environmental_thresholds(id) ON DELETE SET NULL,
  alert_type VARCHAR(48) NOT NULL,
  severity VARCHAR(24) NOT NULL DEFAULT 'warning',
  production_stage VARCHAR(48),
  measured_value DOUBLE PRECISION,
  threshold_min DOUBLE PRECISION,
  threshold_max DOUBLE PRECISION,
  unit_symbol VARCHAR(16),
  message TEXT NOT NULL,
  recommended_action TEXT NOT NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'open',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  acknowledged_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  acknowledged_at TIMESTAMPTZ,
  resolved_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  resolved_at TIMESTAMPTZ,
  resolution_note TEXT
);
CREATE INDEX ix_alerts_status_created ON alerts (status, created_at);

CREATE TABLE reports (
  id SERIAL PRIMARY KEY,
  report_code VARCHAR(48) UNIQUE NOT NULL,
  report_type VARCHAR(32) NOT NULL,
  title VARCHAR(200) NOT NULL,
  period_start DATE NOT NULL,
  period_end DATE NOT NULL,
  unit_id INTEGER REFERENCES production_units(id) ON DELETE SET NULL,
  summary_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  generated_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE waste_baselines (
  id SERIAL PRIMARY KEY,
  unit_id INTEGER REFERENCES production_units(id) ON DELETE SET NULL,
  baseline_date DATE NOT NULL,
  unmanaged_waste_kg_per_month DOUBLE PRECISION NOT NULL DEFAULT 0,
  evidence_source VARCHAR(240) NOT NULL,
  verified BOOLEAN NOT NULL DEFAULT FALSE,
  notes TEXT,
  updated_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE audit_logs (
  id SERIAL PRIMARY KEY,
  user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  username VARCHAR(64),
  role VARCHAR(40),
  action VARCHAR(64) NOT NULL,
  entity_type VARCHAR(64) NOT NULL,
  entity_id VARCHAR(64),
  unit_id INTEGER,
  details_json JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE system_meta (
  key VARCHAR(80) PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

