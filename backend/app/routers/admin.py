import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.config import DATABASE_URL
from app.database import get_db
from app.models import (
    Alert,
    AuditLog,
    BatchStageEvent,
    ContaminationRecord,
    EnvironmentalThreshold,
    Expense,
    HarvestRecord,
    ProductionBatch,
    ProductionUnit,
    Report,
    Sale,
    Sensor,
    SensorReading,
    SpentSubstrate,
    SubstrateBatch,
    SubstrateFormulation,
    SystemMeta,
    Training,
    User,
    WasteBaseline,
    WasteCollection,
    WasteSource,
)
from app.schemas import ProductionUnitCreate, ProductionUnitUpdate, UserCreate, UserUpdate
from app.security import (
    ALL_ROLES,
    ROLE_LABELS,
    UNIT_SCOPED_ROLES,
    get_current_user,
    hash_secret,
    log_audit,
    require_roles,
)
from app.services.seed import seed_database

router = APIRouter(prefix="/api/v1", tags=["Administration & Units"])


@router.get("/units")
def list_units(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ProductionUnit).order_by(ProductionUnit.id.asc())
    if user.role in UNIT_SCOPED_ROLES and user.unit_id:
        q = q.filter(ProductionUnit.id == user.unit_id)
    units = q.all()
    return [
        {
            "id": u.id,
            "code": u.code,
            "name": u.name,
            "unit_type": u.unit_type,
            "location": u.location,
            "district": u.district,
            "capacity_bags": u.capacity_bags,
            "lead_contact_name": u.lead_contact_name,
            "status": u.status,
            "notes": u.notes,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in units
    ]


@router.post("/units", status_code=201)
def create_unit(
    payload: ProductionUnitCreate,
    user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    if db.query(ProductionUnit).filter(ProductionUnit.code == payload.code).first():
        raise HTTPException(status_code=400, detail="Unit code already exists.")
    unit = ProductionUnit(**payload.model_dump())
    db.add(unit)
    db.flush()
    log_audit(db, user, "CREATE_UNIT", "production_unit", unit.id, unit.id, {"code": unit.code, "name": unit.name})
    db.commit()
    db.refresh(unit)
    return {"id": unit.id, "code": unit.code, "name": unit.name, "status": unit.status}


@router.patch("/units/{unit_id}")
def update_unit(
    unit_id: int,
    payload: ProductionUnitUpdate,
    user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    unit = db.query(ProductionUnit).filter(ProductionUnit.id == unit_id).first()
    if not unit:
        raise HTTPException(status_code=404, detail="Production unit not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(unit, k, v)
    log_audit(db, user, "UPDATE_UNIT", "production_unit", unit.id, unit.id, updates)
    db.commit()
    return {"id": unit.id, "code": unit.code, "name": unit.name, "status": unit.status}


@router.get("/admin/users")
def list_users(
    user: User = Depends(require_roles(["admin", "project_manager"])),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.id.asc()).all()
    unit_lookup = {u.id: u.name for u in db.query(ProductionUnit).all()}
    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "role_label": ROLE_LABELS.get(u.role, u.role),
            "unit_id": u.unit_id,
            "unit_name": unit_lookup.get(u.unit_id) if u.unit_id else "All Units",
            "is_active": u.is_active,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in users
    ]


@router.post("/admin/users", status_code=201)
def create_user(
    payload: UserCreate,
    user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    if payload.role not in ALL_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {', '.join(ALL_ROLES)}")
    uname = payload.username.strip().lower()
    email = payload.email.strip().lower()
    if db.query(User).filter((User.username == uname) | (User.email == email)).first():
        raise HTTPException(status_code=400, detail="Username or email already exists.")
    if payload.role in UNIT_SCOPED_ROLES and not payload.unit_id:
        raise HTTPException(status_code=400, detail="Unit-scoped roles must be assigned to a production unit.")
    new_user = User(
        username=uname,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_secret(payload.password),
        role=payload.role,
        unit_id=payload.unit_id,
        is_active=True,
    )
    db.add(new_user)
    db.flush()
    log_audit(db, user, "CREATE_USER", "user", new_user.id, new_user.unit_id, {"username": uname, "role": payload.role})
    db.commit()
    return {"id": new_user.id, "username": new_user.username, "role": new_user.role, "is_active": new_user.is_active}


@router.patch("/admin/users/{target_id}")
def update_user(
    target_id: int,
    payload: UserUpdate,
    user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    updates = payload.model_dump(exclude_unset=True)
    if target.id == user.id and updates.get("is_active") is False:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own admin account.")
    if "role" in updates and updates["role"] not in ALL_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role.")
    if "password" in updates and updates["password"]:
        target.password_hash = hash_secret(updates.pop("password"))
    for k, v in updates.items():
        setattr(target, k, v)
    log_audit(
        db, user,
        "DEACTIVATE_USER" if updates.get("is_active") is False else "UPDATE_USER",
        "user", target.id, target.unit_id,
        {k: v for k, v in updates.items() if k != "password"},
    )
    db.commit()
    return {"id": target.id, "username": target.username, "role": target.role, "is_active": target.is_active}


@router.get("/admin/audit-logs")
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    entity_type: Optional[str] = None,
    user: User = Depends(require_roles(["admin", "project_manager"])),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog).order_by(AuditLog.created_at.desc())
    if entity_type:
        q = q.filter(AuditLog.entity_type == entity_type)
    rows = q.limit(limit).all()
    return [
        {
            "id": r.id,
            "username": r.username,
            "role": r.role,
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "unit_id": r.unit_id,
            "details": r.details_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/admin/backup")
def download_backup(
    user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    log_audit(db, user, "DATABASE_BACKUP", "system", "backup")
    db.commit()

    if DATABASE_URL.startswith("sqlite:///"):
        import sqlite3
        import tempfile
        db_path = Path(DATABASE_URL.replace("sqlite:///", "", 1))
        if db_path.exists():
            tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
            tmp_path = tmp.name
            tmp.close()
            src = sqlite3.connect(str(db_path))
            dst = sqlite3.connect(tmp_path)
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
            data = Path(tmp_path).read_bytes()
            Path(tmp_path).unlink(missing_ok=True)
            return Response(
                content=data,
                media_type="application/octet-stream",
                headers={"Content-Disposition": f'attachment; filename="smartmushroom_backup_{ts}.db"'},
            )

    # Portable JSON snapshot fallback (PostgreSQL or in-memory)
    snapshot = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "production_units": db.query(ProductionUnit).count(),
        "users": db.query(User).count(),
        "sensors": db.query(Sensor).count(),
        "sensor_readings": db.query(SensorReading).count(),
        "waste_collections": db.query(WasteCollection).count(),
        "production_batches": db.query(ProductionBatch).count(),
        "harvest_records": db.query(HarvestRecord).count(),
        "sales": db.query(Sale).count(),
        "expenses": db.query(Expense).count(),
        "spent_substrate": db.query(SpentSubstrate).count(),
        "training": db.query(Training).count(),
        "alerts": db.query(Alert).count(),
        "reports": db.query(Report).count(),
        "note": "For full PostgreSQL dumps run scripts/backup.sh (pg_dump).",
    }
    return Response(
        content=json.dumps(snapshot, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="smartmushroom_summary_{ts}.json"'},
    )


@router.post("/admin/reset-demo-seed")
def reset_demo_seed(
    user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    res = seed_database(db, force=True)
    return res


@router.post("/admin/clear-operational-data")
def clear_operational_data(
    user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """Switch from demo seed to clean live mode while retaining units, users, thresholds, sensors."""
    for tbl in [
        Alert, BatchStageEvent, ContaminationRecord, HarvestRecord,
        SpentSubstrate, Sale, Expense, SensorReading, ProductionBatch,
        WasteCollection, SubstrateBatch, Training, Report, WasteBaseline,
    ]:
        db.query(tbl).delete()
    meta = db.query(SystemMeta).filter(SystemMeta.key == "data_mode").first()
    if meta:
        meta.value = "live"
    else:
        db.add(SystemMeta(key="data_mode", value="live"))
    log_audit(db, user, "CLEAR_SEED_TO_LIVE", "system", "live")
    db.commit()
    return {"mode": "live", "message": "Seed operational records cleared. System ready for live data."}
