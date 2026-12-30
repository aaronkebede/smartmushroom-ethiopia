from datetime import date, datetime, timedelta, timezone
import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Isolate test database before importing app modules
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.name}"
os.environ["AUTO_SEED_DEMO"] = "true"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import DEMO_DEVICE_KEYS, seed_database  # noqa: E402

engine = create_engine(os.environ["DATABASE_URL"], connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    seed_database(db, force=True)
    db.close()
    with TestClient(app) as c:
        yield c
    engine.dispose()
    try:
        os.unlink(_tmp.name)
    except OSError:
        pass


def login(client: TestClient, username: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_health_and_auth_meta(client: TestClient):
    assert client.get("/api/health").status_code == 200
    meta = client.get("/api/v1/auth/meta").json()
    assert len(meta["demo_accounts"]) == 7
    assert meta["provenance"]["is_illustrative_seed"] is True


def test_rbac_and_unit_scoping(client: TestClient):
    admin_h = login(client, "admin", "Admin@2027")
    viewer_h = login(client, "evaluator", "Eval@2027")
    leader_h = login(client, "leader_u1", "Leader@2027")

    # Viewer is read-only
    assert client.get("/api/v1/dashboard", headers=viewer_h).status_code == 200
    assert client.post("/api/v1/admin/users", headers=viewer_h, json={}).status_code == 403
    r_deny = client.post(
        "/api/v1/waste/collections",
        headers=viewer_h,
        json={
            "unit_id": 1, "waste_type": "coffee_husk", "collection_date": date.today().isoformat(),
            "quantity_kg": 10, "supplier_label": "X",
        },
    )
    assert r_deny.status_code == 403

    # Leader scoped to unit 2 (UNIT-HZ-01)
    units_leader = client.get("/api/v1/units", headers=leader_h).json()
    assert len(units_leader) == 1
    assert units_leader[0]["code"] == "UNIT-HZ-01"
    # Trying to query another unit returns 403
    assert client.get("/api/v1/production/batches?unit_id=1", headers=leader_h).status_code == 403
    # Admin sees all 4 units
    assert len(client.get("/api/v1/units", headers=admin_h).json()) == 4


def test_iot_ingest_offline_batch_idempotency_and_alerts(client: TestClient):
    key = DEMO_DEVICE_KEYS["ESP32-ECUSTA-01"]
    headers = {"X-Device-Key": key}

    # Invalid key rejected
    assert client.post("/api/v1/ingest", headers={"X-Device-Key": "wrong"}, json={"temperature_c": 22}).status_code == 401

    # Single abnormal reading flagged invalid
    r_bad = client.post("/api/v1/ingest", headers=headers, json={"temperature_c": 99.0, "humidity_pct": 140.0})
    assert r_bad.status_code == 201
    assert r_bad.json()["status"] == "flagged_invalid"

    # Offline batch sync with idempotent client_reading_id
    cid = "test-offline-unique-001"
    ts = (datetime.now(timezone.utc) - timedelta(minutes=25)).isoformat()
    payload = {
        "readings": [
            {"client_reading_id": cid, "recorded_at": ts, "temperature_c": 29.0, "humidity_pct": 62.0, "synced_from_offline": True},
            {"client_reading_id": cid, "recorded_at": ts, "temperature_c": 29.0, "humidity_pct": 62.0, "synced_from_offline": True},
        ]
    }
    r_batch = client.post("/api/v1/ingest/batch", headers=headers, json=payload)
    assert r_batch.status_code == 201
    data = r_batch.json()
    assert data["accepted"] == 1
    assert data["duplicates_ignored"] == 1
    assert data["alerts_triggered"] >= 1


def test_be_calculation_and_production_lifecycle(client: TestClient):
    tech_h = login(client, "tech", "Tech@2027")

    # Standalone BE formula check (spec p.9: 80 / 100 * 100 = 80%)
    calc = client.post("/api/v1/production/be-calculator", json={"fresh_yield_kg": 80, "dry_substrate_kg": 100})
    assert calc.status_code == 200
    assert calc.json()["biological_efficiency_pct"] == 80.0

    # Seeded SM-2027-001 must match exactly 80% BE
    batches = client.get("/api/v1/production/batches", headers=tech_h).json()
    sm1 = next(b for b in batches if b["batch_code"] == "SM-2027-001")
    assert sm1["fresh_yield_kg"] == 80.0
    assert sm1["biological_efficiency_pct"] == 80.0

    # Create new batch, log harvest, check live BE
    nb = client.post("/api/v1/production/batches", headers=tech_h, json={
        "unit_id": 1, "strain": "Pleurotus ostreatus", "substrate_dry_kg": 50.0, "total_bags": 50, "current_stage": 6,
    })
    assert nb.status_code == 201
    bid = nb.json()["id"]
    hv = client.post("/api/v1/production/harvests", headers=tech_h, json={
        "batch_id": bid, "harvest_date": date.today().isoformat(), "flush_number": 1, "fresh_yield_kg": 25.0,
    })
    assert hv.status_code == 201
    assert hv.json()["batch_metrics"]["biological_efficiency_pct"] == 50.0


def test_sms_safety_gate(client: TestClient):
    tech_h = login(client, "tech", "Tech@2027")
    batches = client.get("/api/v1/production/batches", headers=tech_h).json()
    bid = batches[0]["batch_id"]

    # Create SMS lot -> must default to pending_assessment
    created = client.post("/api/v1/sms", headers=tech_h, json={
        "batch_id": bid, "quantity_generated_kg": 100, "collection_date": date.today().isoformat(),
    })
    assert created.status_code == 201
    sid = created.json()["id"]
    assert created.json()["quality_status"] == "pending_assessment"

    # Attempting to log agricultural reuse before approval must be blocked (400)
    blocked = client.patch(f"/api/v1/sms/{sid}", headers=tech_h, json={"quantity_reused_kg": 80})
    assert blocked.status_code == 400

    # Approving quality first allows reuse logging
    ok = client.patch(f"/api/v1/sms/{sid}", headers=tech_h, json={
        "quality_status": "approved", "ph_value": 6.7, "maturity_visual_ok": True, "quantity_reused_kg": 80,
    })
    assert ok.status_code == 200
    assert ok.json()["quality_status"] == "approved"


def test_environmental_indicators_and_pdf_csv_export(client: TestClient):
    pm_h = login(client, "manager", "Manager@2027")
    ind = client.get("/api/v1/environmental/indicators", headers=pm_h).json()
    assert len(ind["indicators"]) == 10
    assert ind["coffee_waste_utilized_kg"] > 0

    today = date.today()
    rep = client.post("/api/v1/reports/generate", headers=pm_h, json={
        "report_type": "monthly",
        "period_start": today.replace(day=1).isoformat(),
        "period_end": today.isoformat(),
    })
    assert rep.status_code == 201
    rid = rep.json()["id"]

    csv_resp = client.get(f"/api/v1/reports/{rid}/export.csv", headers=pm_h)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]

    pdf_resp = client.get(f"/api/v1/reports/{rid}/export.pdf", headers=pm_h)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

