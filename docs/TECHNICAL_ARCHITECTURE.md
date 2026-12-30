# Technical Architecture — SmartMushroom-Ethiopia (SCBM-PMS)

## 1. Four-Layer System Architecture

```mermaid
flowchart LR
  subgraph L1["Layer 1: Physical IoT Hardware"]
    SHT["SHT31 Temp/RH (or DHT22)"]
    DS["DS18B20 Substrate Probe"]
    OPT["Optional SCD41 CO2 / BH1750"]
    OLED["SSD1306 OLED Display"]
    SD["microSD Offline Queue (/queue.jsonl)"]
    ESP["ESP32 Microcontroller"]
    SHT --> ESP
    DS --> ESP
    OPT --> ESP
    ESP --> OLED
    ESP <--> SD
  end

  subgraph L2["Layer 2: Transmission & Backend"]
    HTTP["HTTP REST (X-Device-Key)"]
    MQTT["Optional Mosquitto + Bridge"]
    API["FastAPI Backend (RBAC + Validation)"]
    DB[("PostgreSQL / SQLite\n22 Relational Tables")]
    HTTP --> API
    MQTT --> HTTP
    API <--> DB
  end

  subgraph L3["Layer 3: Web Dashboard"]
    UI["React + TypeScript + Recharts"]
    PDF["CSV & ReportLab PDF Exports"]
    UI <--> API
    API --> PDF
  end

  subgraph L4["Layer 4: Analytics & Decision Support"]
    THRESH["Stage Threshold Alert Engine"]
    BE["Biological Efficiency & Yield Engine"]
    ECON["Market Margin & Break-Even Engine"]
    ML["Phase 2 ML Readiness Tracker"]
    API --> THRESH
    API --> BE
    API --> ECON
    API --> ML
  end

  ESP --> HTTP
  ESP -.-> MQTT
```

---

## 2. Nine-Stage Production Workflow

```mermaid
flowchart LR
  S1["1. Waste Collection"] --> S2["2. Substrate Prep"]
  S2 --> S3["3. Pasteurization"]
  S3 --> S4["4. Inoculation"]
  S4 --> S5["5. Incubation"]
  S5 --> S6["6. Fruiting"]
  S6 --> S7["7. Harvesting"]
  S7 --> S8["8. Post-Harvest"]
  S8 --> S9["9. SMS Quality Check & Reuse"]
```

Environmental alert thresholds dynamically adapt to the active batch's **strain** and **stage** (e.g., `incubation`: 20–26 °C / 60–75% RH vs `fruiting`: 18–24 °C / 80–92% RH for *Pleurotus ostreatus*).

---

## 3. Core Database Tables (22 Tables)

All 16 specification tables plus 6 supporting normalization/governance tables are implemented in SQLAlchemy (`backend/app/models.py`) and mirrored in PostgreSQL DDL (`database/schema_postgres.sql`):

| Table | Purpose |
|---|---|
| `production_units` | ECUSTA-HLI Demo Center + 3 Community Units (modularly expandable) |
| `users` | 7-role RBAC accounts (`is_active` deactivation supported) |
| `sensors` | ESP32 device fleet, hashed API keys, online threshold, capabilities |
| `sensor_readings` | Time-series readings with unique `client_reading_id` for idempotent offline sync |
| `environmental_thresholds` | Strain & stage-specific Temp, RH, CO₂, substrate temp ranges |
| `waste_sources` | Coffee washing stations, hullers, cooperative mills, maize farms |
| `waste_collection` | Feedstock intake, moisture, supplier, processing, storage, rejected qty |
| `substrate_formulations` | Reusable recipes (`ingredients_json`) with dry % breakdown |
| `substrate_batches` | Prepared & pasteurized substrate batches |
| `production_batches` | `SM-2027-XXX` batches across 9 stages |
| `batch_stage_events` | Timestamped audit history of lifecycle transitions |
| `harvest_records` | Flush-level fresh yield weights & grades |
| `contamination_records` | Contamination incidents & production losses |
| `spent_substrate` | Post-harvest SMS with mandatory quality/maturity gate |
| `sales` | Product sales, retained/spoiled quantities, buyer info, ETB revenue |
| `expenses` | Fixed & variable production/operating costs (ETB) |
| `training` | Aggregate women/youth/men participant counts (PII-protected) |
| `alerts` | Timestamped advisory alerts (`open` / `acknowledged` / `resolved`) |
| `reports` | Monthly/Quarterly/Annual immutable snapshot JSON + CSV/PDF export |
| `waste_baselines` | Evidence backing GEF Indicator #10 |
| `audit_logs` | Institutional audit record of logins, writes, threshold edits, deactivations, backups |
| `system_meta` | Data provenance marker (`demo_seed` vs `live`) |

---

## 4. Security, Privacy & Institutional Ownership

- **Authentication:** PBKDF2-HMAC-SHA256 salted password hashing (120,000 iterations) + HS256 JWT tokens with expiration.
- **Role-Based Access Control (7 Roles):** Enforced server-side on every endpoint via `require_roles(...)`.
- **Unit-Level Isolation:** `community_leader` and `data_entry` are strictly scoped to their assigned `unit_id` (attempts to read/write other units return HTTP `403`).
- **IoT Device Auth:** Devices authenticate with `X-Device-Key` (stored solely as SHA-256 hash; rotatable and revocable at any time).
- **PII Protection:** Training logs store aggregate counts rather than individual phone numbers or IDs.
- **Institutional Control:** ECUSTA-HLI owns the server, database, backups (`GET /api/v1/admin/backup` and `scripts/backup.sh`), and documentation.
- **Auditability:** All material state changes are written to `audit_logs` with actor, role, entity, timestamp, and payload summary.

---

## 5. Offline Synchronization Protocol

1. On Wi-Fi or HTTP failure, the ESP32 appends each reading as one JSON line to `/queue.jsonl` on microSD, stamped with UTC time (if synced via NTP), `client_reading_id`, and `synced_from_offline: true`.
2. Upon reconnection, readings are uploaded in batches of 25 to `POST /api/v1/ingest/batch`.
3. The backend deduplicates on unique `client_reading_id`, flags out-of-physics readings without discarding them, and evaluates stage-specific threshold alerts.
4. Only after HTTP `200`/`201` confirmation does the ESP32 remove synced entries from `/queue.jsonl`.

