from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    BatchStageEvent,
    ContaminationRecord,
    HarvestRecord,
    PRODUCTION_STAGES,
    ProductionBatch,
    STAGE_NAMES,
    SubstrateBatch,
    User,
)
from app.schemas import (
    BECalcRequest,
    ContaminationCreate,
    HarvestCreate,
    ProductionBatchCreate,
    ProductionBatchUpdate,
)
from app.security import (
    assert_record_unit_access,
    enforce_unit_scope,
    get_current_user,
    log_audit,
    require_roles,
)
from app.services.analytics import (
    compute_batch_metrics,
    compute_production_reminders,
    compute_yield_analytics,
)
from app.services.reports import build_csv_bytes

router = APIRouter(prefix="/api/v1/production", tags=["Production, Harvest & Yield"])


def _next_batch_code(db: Session) -> str:
    yr = max(date.today().year, 2027)
    idx = db.query(ProductionBatch).count() + 1
    code = f"SM-{yr}-{idx:03d}"
    while db.query(ProductionBatch).filter(ProductionBatch.batch_code == code).first():
        idx += 1
        code = f"SM-{yr}-{idx:03d}"
    return code


@router.get("/stages")
def list_stages():
    return [{"number": n, "name": name} for n, name in PRODUCTION_STAGES]


@router.get("/batches")
def list_batches(
    unit_id: Optional[int] = None,
    status: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(ProductionBatch).order_by(ProductionBatch.created_at.desc())
    if scoped is not None:
        q = q.filter(ProductionBatch.unit_id == scoped)
    if status:
        q = q.filter(ProductionBatch.status == status)
    rows = q.all()
    out = []
    for b in rows:
        m = compute_batch_metrics(db, b)
        out.append({
            **m,
            "species": b.species,
            "substrate_batch_id": b.substrate_batch_id,
            "substrate_batch_code": b.substrate_batch.batch_code if b.substrate_batch else None,
            "spawn_source": b.spawn_source,
            "spawn_quantity_kg": b.spawn_quantity_kg,
            "waste_collection_date": b.waste_collection_date.isoformat() if b.waste_collection_date else None,
            "substrate_prep_date": b.substrate_prep_date.isoformat() if b.substrate_prep_date else None,
            "pasteurization_date": b.pasteurization_date.isoformat() if b.pasteurization_date else None,
            "inoculation_date": b.inoculation_date.isoformat() if b.inoculation_date else None,
            "incubation_start_date": b.incubation_start_date.isoformat() if b.incubation_start_date else None,
            "incubation_end_date": b.incubation_end_date.isoformat() if b.incubation_end_date else None,
            "fruiting_start_date": b.fruiting_start_date.isoformat() if b.fruiting_start_date else None,
            "expected_harvest_date": b.expected_harvest_date.isoformat() if b.expected_harvest_date else None,
            "completion_date": b.completion_date.isoformat() if b.completion_date else None,
            "notes": b.notes,
        })
    return out


@router.get("/batches/{batch_id}")
def get_batch_detail(
    batch_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    b = db.query(ProductionBatch).filter(ProductionBatch.id == batch_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Production batch not found.")
    assert_record_unit_access(user, b.unit_id)
    metrics = compute_batch_metrics(db, b)
    events = (
        db.query(BatchStageEvent)
        .filter(BatchStageEvent.batch_id == b.id)
        .order_by(BatchStageEvent.stage_number.asc(), BatchStageEvent.entered_at.asc())
        .all()
    )
    harvests = sorted(b.harvests, key=lambda h: h.harvest_date)
    contams = sorted(b.contaminations, key=lambda c: c.record_date, reverse=True)
    return {
        **metrics,
        "species": b.species,
        "spawn_source": b.spawn_source,
        "spawn_quantity_kg": b.spawn_quantity_kg,
        "substrate_batch_code": b.substrate_batch.batch_code if b.substrate_batch else None,
        "substrate_prep_date": b.substrate_prep_date.isoformat() if b.substrate_prep_date else None,
        "inoculation_date": b.inoculation_date.isoformat() if b.inoculation_date else None,
        "incubation_start_date": b.incubation_start_date.isoformat() if b.incubation_start_date else None,
        "incubation_end_date": b.incubation_end_date.isoformat() if b.incubation_end_date else None,
        "fruiting_start_date": b.fruiting_start_date.isoformat() if b.fruiting_start_date else None,
        "completion_date": b.completion_date.isoformat() if b.completion_date else None,
        "notes": b.notes,
        "stage_events": [
            {
                "stage_number": e.stage_number,
                "stage_name": e.stage_name,
                "entered_at": e.entered_at.isoformat(),
                "notes": e.notes,
            }
            for e in events
        ],
        "harvests": [
            {
                "id": h.id,
                "harvest_date": h.harvest_date.isoformat(),
                "flush_number": h.flush_number,
                "fresh_yield_kg": h.fresh_yield_kg,
                "quality_grade": h.quality_grade,
                "bags_harvested": h.bags_harvested,
                "notes": h.notes,
            }
            for h in harvests
        ],
        "contaminations": [
            {
                "id": c.id,
                "record_date": c.record_date.isoformat(),
                "record_type": c.record_type,
                "contaminant_or_cause": c.contaminant_or_cause,
                "affected_bags": c.affected_bags,
                "loss_kg": c.loss_kg,
                "severity": c.severity,
                "action_taken": c.action_taken,
            }
            for c in contams
        ],
    }


@router.post("/batches", status_code=201)
def create_batch(
    payload: ProductionBatchCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    unit_id = enforce_unit_scope(user, payload.unit_id)
    code = payload.batch_code or _next_batch_code(db)
    if db.query(ProductionBatch).filter(ProductionBatch.batch_code == code).first():
        raise HTTPException(status_code=400, detail="Batch code already exists.")

    formulation_id = payload.formulation_id
    if payload.substrate_batch_id:
        sb = db.query(SubstrateBatch).filter(SubstrateBatch.id == payload.substrate_batch_id).first()
        if sb:
            assert_record_unit_access(user, sb.unit_id)
            if formulation_id is None:
                formulation_id = sb.formulation_id
            sb.quantity_used_kg = round(sb.quantity_used_kg + payload.substrate_dry_kg, 2)
            sb.quantity_remaining_kg = round(max(0.0, sb.total_dry_kg - sb.quantity_used_kg - sb.quantity_rejected_kg), 2)

    b = ProductionBatch(
        batch_code=code,
        unit_id=unit_id,
        species=payload.species,
        strain=payload.strain,
        substrate_batch_id=payload.substrate_batch_id,
        formulation_id=formulation_id,
        spawn_source=payload.spawn_source,
        spawn_quantity_kg=payload.spawn_quantity_kg,
        substrate_dry_kg=payload.substrate_dry_kg,
        total_bags=payload.total_bags,
        current_stage=payload.current_stage,
        status="active",
        waste_collection_date=payload.waste_collection_date,
        substrate_prep_date=payload.substrate_prep_date or date.today(),
        inoculation_date=payload.inoculation_date,
        incubation_start_date=payload.inoculation_date if payload.current_stage >= 5 else None,
        notes=payload.notes,
        recorded_by_id=user.id,
    )
    db.add(b)
    db.flush()
    db.add(BatchStageEvent(
        batch_id=b.id,
        stage_number=b.current_stage,
        stage_name=STAGE_NAMES[b.current_stage],
        entered_at=datetime.now(timezone.utc),
        notes="Batch registered",
        recorded_by_id=user.id,
    ))
    log_audit(db, user, "CREATE_BATCH", "production_batch", b.id, b.unit_id, {"batch_code": code})
    db.commit()
    return {"id": b.id, "batch_code": b.batch_code}


@router.patch("/batches/{batch_id}")
def update_batch(
    batch_id: int,
    payload: ProductionBatchUpdate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    b = db.query(ProductionBatch).filter(ProductionBatch.id == batch_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Production batch not found.")
    assert_record_unit_access(user, b.unit_id)

    updates = payload.model_dump(exclude_unset=True)
    stage_note = updates.pop("stage_note", None)
    new_stage = updates.get("current_stage")
    old_stage = b.current_stage

    for k, v in updates.items():
        setattr(b, k, v)

    today = date.today()
    if new_stage is not None and new_stage != old_stage:
        if new_stage == 3 and not b.pasteurization_date:
            b.pasteurization_date = today
        elif new_stage == 4 and not b.inoculation_date:
            b.inoculation_date = today
        elif new_stage == 5 and not b.incubation_start_date:
            b.incubation_start_date = today
        elif new_stage == 6:
            if not b.incubation_end_date:
                b.incubation_end_date = today
            if not b.fruiting_start_date:
                b.fruiting_start_date = today
        db.add(BatchStageEvent(
            batch_id=b.id,
            stage_number=new_stage,
            stage_name=STAGE_NAMES[new_stage],
            entered_at=datetime.now(timezone.utc),
            notes=stage_note or f"Advanced from Stage {old_stage} to Stage {new_stage}",
            recorded_by_id=user.id,
        ))
    if updates.get("status") == "completed" and not b.completion_date:
        b.completion_date = today

    log_audit(db, user, "UPDATE_BATCH", "production_batch", b.id, b.unit_id, updates)
    db.commit()
    return {"id": b.id, "batch_code": b.batch_code, "current_stage": b.current_stage, "status": b.status}


@router.get("/harvests")
def list_harvests(
    unit_id: Optional[int] = None,
    batch_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(HarvestRecord).order_by(HarvestRecord.harvest_date.desc())
    if scoped is not None:
        q = q.filter(HarvestRecord.unit_id == scoped)
    if batch_id is not None:
        q = q.filter(HarvestRecord.batch_id == batch_id)
    return [
        {
            "id": h.id,
            "batch_id": h.batch_id,
            "batch_code": h.batch.batch_code if h.batch else "",
            "unit_id": h.unit_id,
            "harvest_date": h.harvest_date.isoformat(),
            "flush_number": h.flush_number,
            "fresh_yield_kg": h.fresh_yield_kg,
            "quality_grade": h.quality_grade,
            "bags_harvested": h.bags_harvested,
            "notes": h.notes,
        }
        for h in q.all()
    ]


@router.post("/harvests", status_code=201)
def create_harvest(
    payload: HarvestCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    batch = db.query(ProductionBatch).filter(ProductionBatch.id == payload.batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Production batch not found.")
    assert_record_unit_access(user, batch.unit_id)
    h = HarvestRecord(
        batch_id=batch.id,
        unit_id=batch.unit_id,
        harvest_date=payload.harvest_date,
        flush_number=payload.flush_number,
        fresh_yield_kg=payload.fresh_yield_kg,
        quality_grade=payload.quality_grade,
        bags_harvested=payload.bags_harvested,
        notes=payload.notes,
        recorded_by_id=user.id,
    )
    db.add(h)
    if batch.current_stage < 7:
        batch.current_stage = 7
        db.add(BatchStageEvent(
            batch_id=batch.id, stage_number=7, stage_name=STAGE_NAMES[7],
            entered_at=datetime.now(timezone.utc), notes="Auto-advanced on first harvest log", recorded_by_id=user.id,
        ))
    db.flush()
    log_audit(db, user, "CREATE_HARVEST", "harvest", h.id, batch.unit_id, {"batch": batch.batch_code, "kg": payload.fresh_yield_kg})
    db.commit()
    return {"id": h.id, "batch_metrics": compute_batch_metrics(db, batch)}


@router.get("/contaminations")
def list_contaminations(
    unit_id: Optional[int] = None,
    batch_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(ContaminationRecord).order_by(ContaminationRecord.record_date.desc())
    if scoped is not None:
        q = q.filter(ContaminationRecord.unit_id == scoped)
    if batch_id is not None:
        q = q.filter(ContaminationRecord.batch_id == batch_id)
    return [
        {
            "id": c.id,
            "batch_id": c.batch_id,
            "batch_code": c.batch.batch_code if c.batch else "",
            "unit_id": c.unit_id,
            "record_date": c.record_date.isoformat(),
            "record_type": c.record_type,
            "contaminant_or_cause": c.contaminant_or_cause,
            "affected_bags": c.affected_bags,
            "loss_kg": c.loss_kg,
            "severity": c.severity,
            "action_taken": c.action_taken,
            "notes": c.notes,
        }
        for c in q.all()
    ]


@router.post("/contaminations", status_code=201)
def create_contamination(
    payload: ContaminationCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    batch = db.query(ProductionBatch).filter(ProductionBatch.id == payload.batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Production batch not found.")
    assert_record_unit_access(user, batch.unit_id)
    c = ContaminationRecord(
        batch_id=batch.id,
        unit_id=batch.unit_id,
        record_date=payload.record_date,
        record_type=payload.record_type,
        contaminant_or_cause=payload.contaminant_or_cause,
        affected_bags=payload.affected_bags,
        loss_kg=payload.loss_kg,
        severity=payload.severity,
        action_taken=payload.action_taken,
        notes=payload.notes,
        recorded_by_id=user.id,
    )
    db.add(c)
    db.flush()
    log_audit(db, user, "CREATE_CONTAMINATION", "contamination", c.id, batch.unit_id, {"batch": batch.batch_code, "loss_kg": payload.loss_kg})
    db.commit()
    return {"id": c.id, "batch_metrics": compute_batch_metrics(db, batch)}


@router.get("/yield-analytics")
def yield_analytics(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    return compute_yield_analytics(db, scoped)


@router.post("/be-calculator")
def be_calculator(payload: BECalcRequest):
    be = payload.fresh_yield_kg / payload.dry_substrate_kg * 100.0
    yield_per_kg = payload.fresh_yield_kg / payload.dry_substrate_kg
    return {
        "fresh_yield_kg": payload.fresh_yield_kg,
        "dry_substrate_kg": payload.dry_substrate_kg,
        "biological_efficiency_pct": round(be, 2),
        "yield_per_kg_dry_substrate": round(yield_per_kg, 3),
        "formula": "BE (%) = (Fresh mushroom yield (kg) / Dry substrate weight (kg)) × 100",
    }


@router.get("/reminders")
def production_reminders(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    return compute_production_reminders(db, scoped)


@router.get("/batches/export.csv")
def export_batches_csv(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = list_batches(unit_id=unit_id, status=None, user=user, db=db)
    headers = ["batch_code", "unit_name", "strain", "formulation_code", "current_stage_name", "status", "substrate_dry_kg", "total_bags", "fresh_yield_kg", "biological_efficiency_pct", "contaminated_bags", "contamination_pct", "loss_kg", "cycle_duration_days"]
    rows = [[i[h] for h in headers] for i in items]
    return Response(
        content=build_csv_bytes(headers, rows),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="production_batches.csv"'},
    )

