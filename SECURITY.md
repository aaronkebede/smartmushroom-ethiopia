# Security Policy & Production Hardening

## Prototype Credentials Notice

Because this repository is a **GEF SGP OP8 demonstration prototype**, `backend/app/services/seed.py` includes illustrative demo user accounts (`admin`, `manager`, `tech`, `iot`, `leader_u1`, `entry_u1`, `evaluator`) and sample device API keys (`sme_demo_*`) so evaluators can test all 7 RBAC roles and the IoT simulator immediately.

**These values MUST NOT be used in any live, internet-facing, or institutional pilot deployment.**

## Mandatory Checklist Before Production / Pilot Deployment

1. Set `ALLOW_DEMO_LOGIN_HINTS=false` and `AUTO_SEED_DEMO=false` in `.env` (or rotate all seeded account passwords immediately).
2. Set a strong random `JWT_SECRET` (at least 48 random bytes) and strong `POSTGRES_PASSWORD`.
3. Rotate every ESP32 sensor API key via **IoT Monitoring → ESP32 Devices → Rotate Key** and place the real key only inside the gitignored `iot/esp32_firmware/config.h`.
4. Serve the backend behind HTTPS (e.g., Caddy, Nginx, or a managed reverse proxy) and restrict `CORS_ORIGINS` to your actual domain.
5. Configure scheduled database backups using `scripts/backup.sh` and verify restore drills.
6. Keep Mosquitto MQTT authenticated (disable `allow_anonymous true`) if enabling the optional MQTT bridge in production.

## Reporting a Security Issue

Please open a private security advisory through GitHub Security Advisories or contact the project maintainer at **ECUSTA-HLI** before disclosing a vulnerability publicly.
