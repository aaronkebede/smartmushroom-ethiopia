# 5-Minute Live Demonstration Script — GEF SGP OP8 Evaluators

Use this walkthrough during proposal evaluation meetings or while recording the **prototype demonstration video & screenshots** (Deliverable #15).

## Pre-Demo Prep (1 minute)
1. Start the system: `./scripts/start.sh`
2. Open `http://127.0.0.1:8000` in Chrome/Edge at 1280×800 or 1440×900.
3. Have a second terminal ready for the offline sync CLI simulation (optional — can also be triggered directly in the UI!).

---

## Demo Flow

### Step 1 — Login & Role-Based Governance (30 sec)
- Show the **7 role accounts** on the login page (`admin`, `manager`, `tech`, `iot`, `leader_u1`, `entry_u1`, `evaluator`).
- Highlight the **Illustrative Seed Data** badge and explain that all metrics are calculated live from relational DB rows, never hardcoded.
- Click **System Administrator** → Sign In.

### Step 2 — Executive Main Dashboard (45 sec)
- Walk through the 4 KPI groups: **Environmental Monitoring**, **Production Monitoring**, **Circular Economy Indicators**, and **Enterprise Performance (ETB)**.
- Switch the top-bar unit dropdown from **All Production Units** to **Hawassa Zuria Unit 1 – Dore Bafano** to demonstrate multi-unit scoping. Switch back to All Units.
- *Screenshot #1:* Main Dashboard (All Units).

### Step 3 — Live IoT Monitoring, Stage Thresholds & Offline Sync (90 sec)
- Open **IoT Monitoring** → point out Online sensors (Demo Center, Dore Bafano, Tula) and the Offline node (**Tabor Unit**, buffered locally).
- Toggle **Last hour → 24 hours → 7 days → 30 days** on the historical chart and highlight the green fruiting-stage RH reference band.
- Open **Stage Thresholds** → show distinct ranges for `incubation` (20–26°C, 60–75% RH) vs `fruiting` (18–24°C, 80–92% RH).
- Open **ESP32 Devices & Offline Sync**:
  - Click **Trigger Alert** → show a new timestamped advisory alert generated automatically.
  - Click **Simulate Offline Sync (6)** → show 6 readings recovered with `synced_from_offline = true` and zero duplicates.
- Open **Alerts Log** → click **Acknowledge** / **Resolve** on an alert.
- *Screenshot #2:* IoT Live & Historical Charts. *Screenshot #3:* Stage Thresholds & Alerts.

### Step 4 — Coffee Waste Valorization & 9-Stage Production Lifecycle (60 sec)
- Open **Coffee Waste & Substrates** → show total coffee husk/parchment/pulp received, used, remaining, and rejected.
- Click **Formulations & Comparison** → compare `FORM-A` (70/20/10) vs `FORM-B` vs `FORM-C` BE% bar chart.
- Open **Production Batches** → click **SM-2027-001** (80 kg fresh / 100 kg dry = **80.0% BE**) → show the **9-stage lifecycle** pipeline, harvests, and contamination records.
- *Screenshot #4:* Formulations Comparison. *Screenshot #5:* Batch Detail 9-Stage Pipeline.

### Step 5 — Yield Analytics, Transparent ML Readiness & SMS Safety Gate (45 sec)
- Open **Yield & BE Analytics** → type `90` / `100` in the interactive BE calculator, show rule-based advisory recommendations, and point out the **Phase 2 ML Readiness** honesty disclaimer (no unvalidated predictive claims).
- Open **Spent Substrate (SMS)** → highlight the **Quality & Maturity Assessment** safety gate blocking unsafe fertilizer claims.
- *Screenshot #6:* Yield & BE Analytics. *Screenshot #7:* SMS Quality Gate.

### Step 6 — Enterprise Finances, 10 GEF Indicators & PDF Export (45 sec)
- Open **Market & Enterprise** → show sales, fixed/variable expenses, operating margin (ETB), and transparent break-even calculation.
- Open **Impact & Reports** → show all **10 GEF SGP indicators** (including Indicator #10 baseline evidence status) and **Training** tab (PII-protected women/youth/men totals).
- Open **Generated Reports** → click **PDF Report** and open the downloaded ECUSTA-HLI / GEF SGP OP8 PDF!
- *Screenshot #8:* 10 Project Indicators. *Screenshot #9:* Downloaded PDF Report preview.

### Step 7 — Institutional Ownership & Community Scoping (30 sec)
- Sign out → sign in as **Community Production Leader (`leader_u1`)** → show unit dropdown locked strictly to **Dore Bafano (`UNIT-HZ-01`)**.
- Sign back in as `admin` → open **Governance & Hardware** to show Audit Log, Backup Download, Clear to Live Mode, and ESP32 maintenance checklist.

