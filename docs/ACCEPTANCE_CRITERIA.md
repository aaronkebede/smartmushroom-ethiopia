# Deliverables & Acceptance Criteria Traceability

This matrix maps the **Expected Prototype Deliverables (Section 13)** and **Prototype Acceptance Criteria (Section 15)** of the SmartMushroom-Ethiopia technical concept directly to implemented files, API endpoints, UI screens, and automated tests.

## 1. Prototype Acceptance Criteria (Section 15)

| # | Acceptance Criterion | Implementation | Verification |
|---:|---|---|---|
| 1 | Sensors successfully measure temperature and humidity | `iot/esp32_firmware/smartmushroom_esp32.ino` (SHT31 / DHT22 + DS18B20) & `iot/simulator.py` | Simulator verified live; firmware ready for bench flash |
| 2 | Measurements appear on the dashboard | `POST /api/v1/ingest` → `GET /api/v1/dashboard` → `DashboardPage.tsx`, `IoTPage.tsx` | Live smoke test & screenshot check |
| 3 | Historical measurements are stored and displayed | `sensor_readings` table → `GET /api/v1/readings?range=1h\|24h\|7d\|30d\|custom` | Interactive charts + CSV export |
| 4 | Environmental threshold alerts are generated correctly | `backend/app/services/alerts.py` + strain/stage `environmental_thresholds` | `test_iot_ingest_offline_batch_idempotency_and_alerts` |
| 5 | Data retained during internet interruptions & synced afterward | microSD `/queue.jsonl` in ESP32 firmware + `POST /api/v1/ingest/batch` with idempotent `client_reading_id` | `test_iot_ingest_offline_batch_idempotency_and_alerts` + CLI `--offline-burst` |
| 6 | Register coffee-processing waste and create a substrate batch | `POST /api/v1/waste/collections`, `POST /api/v1/waste/substrate-batches` → `WastePage.tsx` | Full UI forms + inventory balance math |
| 7 | Create and update a mushroom production batch | `POST/PATCH /api/v1/production/batches` (9-stage lifecycle + `batch_stage_events`) → `ProductionPage.tsx` | `test_be_calculation_and_production_lifecycle` |
| 8 | Calculate biological efficiency from entered production data | `BE (%) = (Fresh yield / Dry substrate) × 100` in `analytics.py` + `POST /api/v1/production/be-calculator` | `test_be_calculation_and_production_lifecycle` (`SM-2027-001` = 80.0%) |
| 9 | Record harvests, contamination, sales, and expenses | `POST /api/v1/production/harvests`, `/contaminations`, `/api/v1/finance/sales`, `/expenses` | `ProductionPage.tsx` & `FinancePage.tsx` |
| 10 | Calculate waste utilization and spent substrate reuse | `compute_waste_summary()`, `compute_sms_summary()` + quality approval gate in `routers/sms.py` | `test_sms_safety_gate` |
| 11 | Project-level reports can be generated and exported | `POST /api/v1/reports/generate`, `GET .../export.csv`, `GET .../export.pdf` (ReportLab) | `test_environmental_indicators_and_pdf_csv_export` |
| 12 | Supports multiple production units and different user roles | 4 seeded units (modularly expandable) + 7 RBAC roles + strict unit scoping in `security.py` | `test_rbac_and_unit_scoping` |

## 2. Expected Deliverables Status (Section 13)

| # | Deliverable | Status | Location |
|---:|---|---|---|
| 1 | Functional web-based dashboard | Implemented | `frontend/src/` |
| 2 | Working IoT monitoring device using ESP32 | Firmware & wiring ready *(physical assembly pending hardware procurement)* | `iot/esp32_firmware/`, `docs/HARDWARE_AND_MAINTENANCE.md` |
| 3 | Live temperature & relative humidity monitoring | Implemented | `IoTPage.tsx`, `GET /api/v1/sensors` |
| 4 | Historical environmental data visualization | Implemented | `IoTPage.tsx` (`1h`, `24h`, `7d`, `30d`, `custom`) |
| 5 | Configurable thresholds & alert system | Implemented | `GET/POST/PATCH /api/v1/thresholds`, `/alerts` |
| 6 | Coffee waste collection & substrate module | Implemented | `WastePage.tsx`, `routers/waste.py` |
| 7 | Mushroom production batch management module | Implemented | `ProductionPage.tsx`, `routers/production.py` |
| 8 | Harvest & biological efficiency calculator | Implemented | `YieldAnalyticsPage.tsx`, `analytics.py` |
| 9 | Spent mushroom substrate tracking module | Implemented (with quality gate) | `SMSPage.tsx`, `routers/sms.py` |
| 10 | Basic sales & expense recording module | Implemented (ETB + break-even) | `FinancePage.tsx`, `routers/finance.py` |
| 11 | Environmental impact reporting dashboard | Implemented (all 10 GEF indicators) | `ImpactReportsPage.tsx`, `routers/reports.py` |
| 12 | Administrator & user login system | Implemented (7 RBAC roles + deactivation + audit log) | `LoginPage.tsx`, `AdminPage.tsx`, `routers/auth.py`, `routers/admin.py` |
| 13 | Database & technical documentation | Implemented (22 tables SQLAlchemy + PostgreSQL DDL) | `database/schema_postgres.sql`, `docs/TECHNICAL_ARCHITECTURE.md` |
| 14 | Working demo with real sensor readings & pilot data | Simulator & seed ready *(awaiting live pilot sensors & field batches)* | `iot/simulator.py`, `backend/app/services/seed.py` |
| 15 | Demo video & screenshots for GEF SGP application | Screenshots captured; demo script ready for video recording | `docs/screenshots/`, `docs/DEMO_SCRIPT_GEF_SGP.md` |
