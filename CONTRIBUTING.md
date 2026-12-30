# Contributing to SmartMushroom-Ethiopia (SCBM-PMS)

Contributions that improve reliability, affordability, low-connectivity resilience, localization (e.g., Amharic/Sidamu Afoo UI labels), or hardware compatibility for community-based oyster mushroom enterprises are welcome.

## Development Workflow

1. Fork the repository and create a feature branch from `main`.
2. Install local dependencies:
   ```bash
   make setup
   ```
3. Run the backend and frontend during development:
   ```bash
   make dev-api   # Terminal 1 — FastAPI on :8000
   make dev-ui    # Terminal 2 — Vite + React on :5173
   ```
4. Before opening a pull request, run:
   ```bash
   make test
   ```
   This executes the full `pytest` API/RBAC/IoT/BE/SMS/PDF suite and the TypeScript + Vite production build.

## Key Engineering Principles

- **Keep data honest:** Never hardcode dashboard KPIs or claim unvalidated ML prediction accuracy. All metrics must be computed from database records.
- **Protect unit boundaries:** Any new endpoint touching unit-level data must call `enforce_unit_scope()` or `assert_record_unit_access()`.
- **Offline-first IoT:** Preserve idempotent `client_reading_id` handling for buffered ESP32 batch uploads.
- **SMS safety gate:** Never automatically mark spent mushroom substrate as safe fertilizer; keep the quality/maturity assessment requirement intact.
- **Avoid proprietary lock-in:** Prefer open-source tools and affordable components suitable for university and community deployment in Ethiopia.
