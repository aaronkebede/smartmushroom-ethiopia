# API Reference Summary

Full interactive OpenAPI (Swagger) documentation is served automatically at **`/docs`** (and ReDoc at **`/redoc`**) whenever the backend is running.

All authenticated endpoints require:
```http
Authorization: Bearer <access_token>
```
IoT ingestion endpoints require:
```http
X-Device-Key: <device_api_key>
```

## Endpoint Groups

| Prefix | Purpose | Key Endpoints |
|---|---|---|
| `/api/health` | Service health check | `GET /api/health` |
| `/api/v1/auth` | Login, JWT session, demo metadata | `GET /meta`, `POST /login`, `GET /me` |
| `/api/v1/dashboard` | Unified computed KPIs & charts | `GET /dashboard?unit_id=` |
| `/api/v1/units` | Production units management | `GET /units`, `POST /units`, `PATCH /units/{id}` |
| `/api/v1/admin` | Users, RBAC, audit logs, backups, seed controls | `GET/POST /users`, `PATCH /users/{id}`, `GET /audit-logs`, `GET /backup`, `POST /reset-demo-seed`, `POST /clear-operational-data` |
| `/api/v1/ingest` | ESP32 telemetry & offline batch sync | `POST /ingest`, `POST /ingest/batch` |
| `/api/v1/sensors` | Fleet registry, keys, simulator | `GET/POST /sensors`, `PATCH /sensors/{id}`, `POST /sensors/{id}/rotate-key`, `POST /sensors/simulate` |
| `/api/v1/readings` | Historical time-series & CSV export | `GET /readings?range=1h\|24h\|7d\|30d\|custom`, `GET /readings/export.csv` |
| `/api/v1/thresholds` | Strain & stage environmental ranges | `GET/POST /thresholds`, `PATCH /thresholds/{id}` |
| `/api/v1/alerts` | Advisory alert lifecycle | `GET /alerts`, `POST /alerts/{id}/acknowledge`, `POST /alerts/{id}/resolve` |
| `/api/v1/waste` | Suppliers, collections, formulations, substrate batches | `GET /summary`, `GET/POST /sources`, `GET/POST /formulations`, `GET/POST /substrate-batches`, `GET/POST/PATCH /collections`, `GET /collections/export.csv` |
| `/api/v1/production` | 9-stage batches, harvests, contamination, BE, reminders | `GET /stages`, `GET/POST /batches`, `GET/PATCH /batches/{id}`, `GET/POST /harvests`, `GET/POST /contaminations`, `GET /yield-analytics`, `POST /be-calculator`, `GET /reminders`, `GET /batches/export.csv` |
| `/api/v1/sms` | Spent substrate + mandatory quality gate | `GET/POST /sms`, `PATCH /sms/{id}` |
| `/api/v1/finance` | Sales, fixed/variable expenses, margin, break-even | `GET /summary`, `GET/POST /sales`, `GET/POST /expenses`, `GET /sales/export.csv`, `GET /expenses/export.csv` |
| `/api/v1/environmental` | 10 GEF indicators, training, baseline evidence | `GET /indicators`, `GET/POST /training`, `GET/POST /baselines` |
| `/api/v1/reports` | Generated snapshots + CSV/PDF export | `GET /reports`, `POST /reports/generate`, `GET /reports/{id}/export.csv`, `GET /reports/{id}/export.pdf` |

## Example: Offline Batch Sync Request

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ingest/batch \
  -H "Content-Type: application/json" \
  -H "X-Device-Key: sme_demo_dore_room_01_key" \
  -d '{
    "readings": [
      {
        "client_reading_id": "ESP32-DORE-01-1735584000-001",
        "recorded_at": "2026-12-30T19:00:00Z",
        "temperature_c": 22.1,
        "humidity_pct": 84.5,
        "substrate_temp_c": 23.0,
        "synced_from_offline": true
      }
    ]
  }'
```
Response:
```json
{
  "device_uid": "ESP32-DORE-01",
  "received": 1,
  "accepted": 1,
  "duplicates_ignored": 0,
  "flagged_invalid": 0,
  "alerts_triggered": 0
}
```
Re-sending the same `client_reading_id` is safely ignored (`duplicates_ignored: 1`).
