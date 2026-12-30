# SmartMushroom-Ethiopia (SCBM-PMS)

**Smart Circular Bioeconomy and Mushroom Production Monitoring System**  
Functional IoT-enabled digital prototype accompanying the **GEF SGP OP8** project proposal:  
*Establishing Community-Based Circular Bioeconomy Enterprises through Coffee-Processing Waste Valorization and Smart Oyster Mushroom Production in Hawassa Zuria and Hawassa City, Sidama, Ethiopia.*

**Project Applicant / Institutional Data Owner:** Ethiopian Catholic University of Saint Thomas Aquinas – Higher Learning Institute (**ECUSTA-HLI**)

---

## Quick Start (Single Command)

```bash
cd smartmushroom-ethiopia
./scripts/start.sh
```

Then open:
- **Web Dashboard:** http://127.0.0.1:8000
- **Interactive API Docs (Swagger):** http://127.0.0.1:8000/docs

> **PostgreSQL + Mosquitto MQTT deployment:** run `docker compose up --build` (see [docker-compose.yml](docker-compose.yml)).

---

## Prototype Demo Role Accounts (7 RBAC Roles)

| Role | Username | Password | Unit Scope |
|---|---|---|---|
| System Administrator | `admin` | `Admin@2027` | All Units |
| Project Manager | `manager` | `Manager@2027` | All Units |
| Technical Officer | `tech` | `Tech@2027` | All Units |
| IoT Monitoring Officer | `iot` | `IoT@2027` | All Units |
| Community Production Leader | `leader_u1` | `Leader@2027` | Dore Bafano (`UNIT-HZ-01`) only |
| Data-Entry Officer | `entry_u1` | `Entry@2027` | Dore Bafano (`UNIT-HZ-01`) only |
| Viewer / Evaluator (GEF SGP) | `evaluator` | `Eval@2027` | All Units (read-only) |

> Set `ALLOW_DEMO_LOGIN_HINTS=false` in production to hide autofill hints on the login screen.

---

## Data Provenance Notice

The prototype automatically loads an **illustrative Sidama pilot dataset** (`data_mode = "demo_seed"`) so evaluators can inspect every dashboard KPI, chart, alert, biological efficiency calculation, and PDF/CSV report immediately. Every metric on the screen is computed dynamically by the FastAPI backend from relational database rows—**never hardcoded**.

An administrator can switch to clean operational mode via **Governance & Hardware → Clear to Live Mode** or reload fixtures via **Reset Demo Seed**.

---

## System Modules & Architecture

- **Module 1 — Main Dashboard:** Environmental, production, circular economy, and ETB enterprise KPIs; 24h trend chart; formulation BE comparison; waste feedstock mix; active alerts & reminders.
- **Module 2 — IoT Environmental Monitoring:** Live ESP32 sensor cards (`Online`/`Offline` staleness check), historical graphs (`1h`, `24h`, `7d`, `30d`, `custom`), stage- and strain-specific thresholds, advisory alert log (`open` → `acknowledged` → `resolved`), device key management, deactivation, and offline microSD burst sync simulator.
- **Module 3 — Coffee Waste & Substrate Management:** Suppliers, waste collections (husk, parchment, pulp, maize, enset), automatic storage/rejected inventory math, reusable formulations & side-by-side BE comparison, substrate batches, CSV export.
- **Module 4 — Mushroom Production Management:** Unique `SM-2027-XXX` batches, full 9-stage lifecycle pipeline with event history, harvest flushes, contamination/loss records, automated activity reminders.
- **Module 5 — Yield & Biological Efficiency (BE) Calculator:** Interactive calculator (`BE% = Fresh ÷ Dry × 100`), DB-computed analytics by batch/formulation/unit, rule-based decision support advisories, and transparent **Phase 2 ML Readiness** tracker (no fabricated predictions claimed!).
- **Module 6 — Spent Mushroom Substrate (SMS) Management:** Mandatory **Quality & Maturity Assessment** gate (`pending_assessment` → `approved` / `quarantined` / `rejected`). The API blocks logging agricultural reuse until quality is approved.
- **Module 7 — Market & Enterprise Management:** Sales, fixed/variable expenses (ETB), gross operating margin, unsold production, per-batch profitability, transparent break-even formula, CSV exports.
- **Module 8 — Environmental Impact & Reporting:** All 10 GEF SGP indicators dynamically computed, Indicator #10 baseline evidence ledger, PII-protected aggregate women/youth/men training log, Monthly/Quarterly/Annual snapshots with **CSV & formatted PDF exports**.
- **Governance & Hardware:** 7-role RBAC enforcement, unit-scoped data ownership, user & device deactivation, timestamped audit logs, database backup downloads, and inline ESP32 pinout & maintenance instructions.

---

## IoT Hardware, Firmware & Simulator

- **ESP32 Arduino / PlatformIO firmware:** [`iot/esp32_firmware/smartmushroom_esp32.ino`](iot/esp32_firmware/smartmushroom_esp32.ino)
- **Python ESP32 & Offline-Sync Simulator (stdlib only):**
  ```bash
  # Live reading
  python3 iot/simulator.py --unit ESP32-ECUSTA-01 --key sme_demo_ecusta_room_01_key --once
  # Trigger fruiting threshold alert
  python3 iot/simulator.py --unit ESP32-ECUSTA-01 --key sme_demo_ecusta_room_01_key --once --anomaly
  # Simulate Wi-Fi outage buffering 8 readings locally then batch-syncing
  python3 iot/simulator.py --unit ESP32-DORE-01 --key sme_demo_dore_room_01_key --offline-burst 8
  ```
- **Optional MQTT → HTTP Bridge:** [`iot/mqtt_bridge.py`](iot/mqtt_bridge.py)

---

## Repository Structure

```text
smartmushroom-ethiopia/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entrypoint + SPA serving
│   │   ├── config.py            # Env settings & persistent JWT secret
│   │   ├── database.py          # SQLAlchemy (SQLite default / PostgreSQL ready)
│   │   ├── models.py            # 21 normalized relational tables
│   │   ├── schemas.py           # Pydantic v2 validation schemas
│   │   ├── security.py          # PBKDF2 hashing, JWT, 7-role RBAC, device keys, audit
│   │   ├── routers/             # auth, admin, iot, waste, production, sms, finance, reports
│   │   └── services/            # alerts, analytics, reports (CSV/PDF), seed
│   └── tests/test_api.py        # End-to-end API, RBAC, offline sync, BE, SMS & PDF tests
├── frontend/                    # React 18 + TypeScript + Tailwind + Recharts
├── iot/
│   ├── esp32_firmware/          # Arduino C++ firmware + PlatformIO config
│   ├── simulator.py             # Live/anomaly/offline-buffer CLI simulator
│   └── mqtt_bridge.py           # Optional Mosquitto MQTT bridge
├── database/schema_postgres.sql # PostgreSQL 15+ DDL mirror
├── docs/
│   ├── TECHNICAL_ARCHITECTURE.md
│   ├── HARDWARE_AND_MAINTENANCE.md
│   └── DEMO_SCRIPT_GEF_SGP.md
├── scripts/
│   ├── start.sh                 # One-command server launch
│   └── backup.sh                # SQLite / PostgreSQL backup script
└── docker-compose.yml           # Full PostgreSQL + Mosquitto + API stack
```

---

## Documentation Links

- [Technical Architecture & Data Flow](docs/TECHNICAL_ARCHITECTURE.md)
- [Hardware Selection, Wiring & Maintenance Guide](docs/HARDWARE_AND_MAINTENANCE.md)
- [5-Minute GEF SGP OP8 Live Demo Script](docs/DEMO_SCRIPT_GEF_SGP.md)
- [PostgreSQL Schema DDL](database/schema_postgres.sql)

