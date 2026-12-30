<div align="center">

# SmartMushroom-Ethiopia (SCBM-PMS)

**Smart Circular Bioeconomy and Mushroom Production Monitoring System**

IoT-enabled digital prototype transforming coffee-processing waste into smart oyster mushroom production  
**Hawassa Zuria & Hawassa City, Sidama, Ethiopia · ECUSTA-HLI · GEF SGP OP8 Proposal Prototype**

[![CI](https://github.com/aaronkebede/smartmushroom-ethiopia/actions/workflows/ci.yml/badge.svg)](https://github.com/aaronkebede/smartmushroom-ethiopia/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-1F4E3D.svg)](LICENSE)
[![Backend: FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.12-2D6A4F.svg)](backend/)
[![Frontend: React](https://img.shields.io/badge/Frontend-React%2018%20%7C%20TypeScript-8B5A2B.svg)](frontend/)
[![IoT: ESP32](https://img.shields.io/badge/IoT-ESP32%20%7C%20SHT31%20%7C%20microSD-1F4E3D.svg)](iot/esp32_firmware/)
[![Database: PostgreSQL](https://img.shields.io/badge/DB-PostgreSQL%20%7C%20SQLite-245740.svg)](database/schema_postgres.sql)

</div>

---

## Table of Contents

- [Project Overview](#project-overview)
- [Prototype Preview](#prototype-preview)
- [System Architecture](#system-architecture)
- [Functional Modules](#functional-modules)
- [Quick Start](#quick-start)
- [Demo Role Accounts (7 RBAC Roles)](#demo-role-accounts-7-rbac-roles)
- [IoT Hardware, ESP32 Firmware & Offline Sync](#iot-hardware-esp32-firmware--offline-sync)
- [Data Provenance, SMS Safety & Honest ML Scope](#data-provenance-sms-safety--honest-ml-scope)
- [Repository Structure](#repository-structure)
- [Documentation & Verification](#documentation--verification)
- [License & Institutional Ownership](#license--institutional-ownership)

---

## Project Overview

This repository provides the functional digital prototype accompanying the **GEF Small Grants Programme (SGP) OP8** project proposal submitted by the **Ethiopian Catholic University of Saint Thomas Aquinas – Higher Learning Institute (ECUSTA-HLI)**:

> *Establishing Community-Based Circular Bioeconomy Enterprises through Coffee-Processing Waste Valorization and Smart Oyster Mushroom Production in Hawassa Zuria and Hawassa City, Sidama, Ethiopia.*

It models one **shared demonstration & training center** (`UNIT-DEMO-00`) and **three community-managed production units** (`UNIT-HZ-01` Dore Bafano, `UNIT-HZ-02` Tula, `UNIT-HC-03` Tabor), modularly expandable to additional rooms and cooperatives without redesigning the platform.

Every KPI, chart, alert, biological efficiency calculation, margin metric, and PDF/CSV report is computed dynamically by the FastAPI backend from relational database records—**never hardcoded**.

---

## Prototype Preview

> Screenshots below are captured directly from the live running prototype using illustrative Sidama demonstration seed data (`data_mode = "demo_seed"`).

| Executive Dashboard (All 4 Units) | IoT Environmental Monitoring & Stage Thresholds |
| :---: | :---: |
| ![Overview Dashboard](docs/screenshots/02-dashboard.png) | ![IoT Environmental Monitoring](docs/screenshots/03-iot-monitoring.png) |

| Coffee Waste & Substrate Formulations | 9-Stage Production Lifecycle |
| :---: | :---: |
| ![Substrate Formulations](docs/screenshots/04-waste-formulations.png) | ![Production Batches](docs/screenshots/05-production-batches.png) |

| Yield, Biological Efficiency & ML Readiness | 10 GEF SGP OP8 Environmental Indicators |
| :---: | :---: |
| ![Yield and BE Analytics](docs/screenshots/06-yield-analytics.png) | ![Environmental Impact Indicators](docs/screenshots/07-impact-reports.png) |

<details>
<summary>View Sign-In Screen (7-Role RBAC Demo Switcher)</summary>

![Login Page](docs/screenshots/01-login.png)

</details>

---

## System Architecture

```mermaid
flowchart LR
  subgraph L1["Layer 1: Physical IoT Hardware"]
    SHT["SHT31 Temp/RH (or DHT22)"]
    DS["DS18B20 Substrate Probe"]
    OPT["Optional SCD41 CO₂ / BH1750"]
    OLED["SSD1306 OLED Display"]
    SD["microSD Queue (/queue.jsonl)"]
    ESP["ESP32 Microcontroller"]
    SHT --> ESP
    DS --> ESP
    OPT --> ESP
    ESP --> OLED
    ESP <--> SD
  end

  subgraph L2["Layer 2: Backend & Storage"]
    API["FastAPI REST API\n(7-Role RBAC + Device Auth)"]
    MQTT["Optional Mosquitto + Bridge"]
    DB[("PostgreSQL 16 / SQLite\n22 Relational Tables")]
    MQTT --> API
    API <--> DB
  end

  subgraph L3["Layer 3: Web Dashboard"]
    UI["React 18 + TypeScript + Recharts"]
    EXP["CSV & ReportLab PDF Exports"]
    UI <--> API
    API --> EXP
  end

  subgraph L4["Layer 4: Analytics & Advisory"]
    ALR["Stage-Specific Alert Engine"]
    BE["Biological Efficiency Engine"]
    FIN["ETB Margin & Break-Even Engine"]
    ML["Phase 2 ML Readiness Tracker"]
    API --> ALR
    API --> BE
    API --> FIN
    API --> ML
  end

  ESP -- "HTTP POST (X-Device-Key)\n+ Batch Offline Sync" --> API
  ESP -. "Optional MQTT" .-> MQTT
```

---

## Functional Modules

| Module | Capabilities |
|---|---|
| **1. Main Dashboard** | Live environmental, production, circular economy, and ETB enterprise KPIs; unit switcher; 24h Temp/RH trend; formulation BE bar chart; waste feedstock mix; active alerts & activity reminders |
| **2. IoT Environmental Monitoring** | Live ESP32 cards (`Online` / `Offline` staleness detection), historical charts (`1h`, `24h`, `7d`, `30d`, `custom`), strain- and stage-specific thresholds, advisory alert lifecycle (`open` → `acknowledged` → `resolved`), API key rotation, device deactivation, in-UI simulator & offline sync |
| **3. Coffee Waste & Substrates** | Supplier registry, intake tracking (husk, parchment, pulp, maize, enset), automatic storage/rejected balance math, reusable formulations & side-by-side BE comparison, substrate batches, CSV export |
| **4. Mushroom Production Management** | Unique `SM-2027-XXX` batches, full **9-stage lifecycle** pipeline with timestamped event history, harvest flushes, contamination & loss logs, automated reminders |
| **5. Yield & BE Calculator** | Interactive calculator (`BE (%) = Fresh ÷ Dry × 100`), DB analytics by batch/formulation/unit, rule-based decision support advisories, transparent Phase 2 ML readiness tracker |
| **6. Spent Substrate (SMS)** | Post-harvest composting & reuse tracking with a **mandatory quality & maturity gate** (`pending_assessment` → `approved` / `quarantined` / `rejected`) enforced server-side |
| **7. Market & Enterprise (ETB)** | Sales, fixed/variable expenses, gross operating margin, unsold production, per-batch profitability, transparent break-even volume calculation, CSV exports |
| **8. Environmental Impact & Reports** | All **10 GEF SGP indicators** dynamically computed, baseline evidence ledger for Indicator #10, PII-protected aggregate women/youth/men training log, Monthly/Quarterly/Annual snapshots with **CSV & formatted PDF exports** |
| **Governance & Hardware** | 7-role RBAC user accounts, unit-level isolation, user & device deactivation, timestamped audit logs, DB backups, demo-to-live reset, ESP32 wiring & humid-room maintenance checklist |

---

## Quick Start

### Option A — Single-Command Local Demo (SQLite, Zero Extra Services)

Prerequisites: **Python 3.12+** and **Node.js 20+**.

```bash
git clone https://github.com/aaronkebede/smartmushroom-ethiopia.git
cd smartmushroom-ethiopia
make setup
make start
```

Or run `./scripts/start.sh` directly after installing dependencies.

- **Web Dashboard:** http://127.0.0.1:8000
- **Interactive API Docs (Swagger):** http://127.0.0.1:8000/docs

### Option B — Full Stack with Docker Compose (PostgreSQL 16 + Mosquitto MQTT)

```bash
cp .env.example .env
docker compose up --build
```

### Option C — Development Mode & Tests

```bash
make dev-api     # FastAPI backend with hot-reload on :8000
make dev-ui      # Vite React dev server on :5173 (proxies /api to :8000)
make test        # Runs pytest suite + TypeScript/Vite production build
make backup      # Creates SQLite or PostgreSQL backup snapshot in backups/
```

---

## Demo Role Accounts (7 RBAC Roles)

> **Security notice:** These credentials exist **strictly for local and proposal demonstration** (`ALLOW_DEMO_LOGIN_HINTS=true`). Review [SECURITY.md](SECURITY.md) before any live deployment.

| Role | Username | Password | Unit Scope |
|---|---|---|---|
| System Administrator | `admin` | `Admin@2027` | All Units |
| Project Manager | `manager` | `Manager@2027` | All Units |
| Technical Officer | `tech` | `Tech@2027` | All Units |
| IoT Monitoring Officer | `iot` | `IoT@2027` | All Units |
| Community Production Leader | `leader_u1` | `Leader@2027` | Dore Bafano (`UNIT-HZ-01`) only |
| Data-Entry Officer | `entry_u1` | `Entry@2027` | Dore Bafano (`UNIT-HZ-01`) only |
| Viewer / Evaluator (GEF SGP) | `evaluator` | `Eval@2027` | All Units (read-only) |

---

## IoT Hardware, ESP32 Firmware & Offline Sync

- **Firmware (Arduino / PlatformIO):** [`iot/esp32_firmware/smartmushroom_esp32.ino`](iot/esp32_firmware/smartmushroom_esp32.ino) — supports SHT31 (recommended for 80–95% RH fruiting rooms) or DHT22, DS18B20 substrate probe, SSD1306 OLED, optional SCD41 CO₂ / BH1750 light sensors, and **microSD `/queue.jsonl` offline buffering** with idempotent `client_reading_id` batch sync.
- **Python Simulator (stdlib only — no extra installs):**
  ```bash
  make sim-live      # Sends 1 normal reading from ESP32-ECUSTA-01
  make sim-alert     # Triggers a fruiting-stage humidity/temp threshold alert
  make sim-offline   # Buffers 8 readings locally, then flushes via /api/v1/ingest/batch
  ```
- **Optional MQTT Bridge:** [`iot/mqtt_bridge.py`](iot/mqtt_bridge.py) forwards `smartmushroom/+/telemetry` messages from Mosquitto to the FastAPI ingestion endpoint.
- See [`docs/HARDWARE_AND_MAINTENANCE.md`](docs/HARDWARE_AND_MAINTENANCE.md) for the bill of materials, ESP32 pinout, calibration steps, and humid-room maintenance schedule.

---

## Data Provenance, SMS Safety & Honest ML Scope

- **Illustrative Seed Data:** The database boots with labeled illustrative Sidama pilot records (`data_mode = "demo_seed"`) so evaluators can inspect realistic workflows right away. Administrators can switch to an empty production database via **Governance & Hardware → Clear to Live Mode** or reload fixtures via **Reset Demo Seed**.
- **Spent Mushroom Substrate Safety:** SMS is **never** automatically classified as safe fertilizer. The API rejects agricultural reuse updates (`HTTP 400`) until a documented quality and maturity assessment marks the lot `approved`.
- **Transparent ML Roadmap:** No predictive machine-learning yield or contamination accuracy is claimed prior to real data collection. The prototype ships rule-based advisories and a Phase 2 ML Readiness tracker (`completed_batches` & `sensor_readings` progress vs validation targets).
- **Institutional Control & Privacy:** Training sessions record aggregate women/youth/men counts (no individual PII), every material change is written to `audit_logs`, and **ECUSTA-HLI** retains institutional database ownership and backup access.

---

## Repository Structure

```text
smartmushroom-ethiopia/
├── .github/workflows/ci.yml      # GitHub Actions: pytest + frontend build
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI entrypoint + SPA static serving
│   │   ├── config.py             # Environment config & persistent JWT secret
│   │   ├── database.py           # SQLAlchemy engine (SQLite default / PostgreSQL ready)
│   │   ├── models.py             # 22 normalized relational tables
│   │   ├── schemas.py            # Pydantic v2 validation schemas
│   │   ├── security.py           # PBKDF2 hashing, JWT, 7-role RBAC, device keys, audit
│   │   ├── routers/              # auth, admin, iot, waste, production, sms, finance, reports
│   │   └── services/             # alerts, analytics, reports (CSV/PDF), seed
│   ├── tests/test_api.py         # End-to-end API, RBAC, offline sync, BE, SMS & PDF tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                     # React 18 + TypeScript + Tailwind + Recharts
│   └── src/
│       ├── components/           # BrandLogo, shared UI primitives
│       ├── lib/api.ts            # Typed fetch/download/formatting helpers
│       ├── pages/                # Login + all 8 modules + Governance/Hardware
│       └── types/index.ts        # Shared interfaces & RBAC capability sets
├── iot/
│   ├── esp32_firmware/           # Arduino C++ firmware, config.example.h, platformio.ini
│   ├── simulator.py              # Live, anomaly & offline-buffer CLI simulator
│   └── mqtt_bridge.py            # Optional Mosquitto MQTT -> HTTP bridge
├── database/schema_postgres.sql  # PostgreSQL 15+ DDL mirror (22 tables)
├── docs/
│   ├── screenshots/              # Captured live prototype screenshots
│   ├── ACCEPTANCE_CRITERIA.md    # Section 13 & 15 traceability matrix
│   ├── API_REFERENCE.md          # Endpoint summary & offline batch example
│   ├── TECHNICAL_ARCHITECTURE.md # 4-layer architecture, schema & sync protocol
│   ├── HARDWARE_AND_MAINTENANCE.md # BOM, pinout, calibration & scaling guide
│   └── DEMO_SCRIPT_GEF_SGP.md    # 5-minute evaluator walkthrough & video guide
├── scripts/
│   ├── start.sh                  # Single-command server launch
│   └── backup.sh                 # SQLite / PostgreSQL backup script
├── .env.example
├── CONTRIBUTING.md
├── docker-compose.yml            # PostgreSQL 16 + Mosquitto MQTT + API/Web stack
├── LICENSE                       # MIT License
├── Makefile                      # Developer & simulator shortcuts
└── SECURITY.md                   # Hardening checklist before pilot deployment
```

---

## Documentation & Verification

- [Deliverables & Acceptance Criteria Matrix](docs/ACCEPTANCE_CRITERIA.md)
- [Technical Architecture & Offline Sync Protocol](docs/TECHNICAL_ARCHITECTURE.md)
- [API Reference Summary](docs/API_REFERENCE.md)
- [Hardware Selection, Wiring & Maintenance Guide](docs/HARDWARE_AND_MAINTENANCE.md)
- [5-Minute GEF SGP OP8 Live Demo Script](docs/DEMO_SCRIPT_GEF_SGP.md)
- [PostgreSQL Schema DDL (22 tables)](database/schema_postgres.sql)
- [Security & Production Hardening](SECURITY.md)
- [Contributing Guidelines](CONTRIBUTING.md)

---

## License & Institutional Ownership

Released under the [MIT License](LICENSE).  
Project applicant & institutional custodian: **Ethiopian Catholic University of Saint Thomas Aquinas – Higher Learning Institute (ECUSTA-HLI)**, Hawassa, Sidama, Ethiopia.
