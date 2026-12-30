from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    SubstrateBatch,
    SubstrateFormulation,
    User,
    WasteCollection,
    WasteSource,
)
from app.schemas import (
    FormulationCreate,
    SubstrateBatchCreate,
    WasteCollectionCreate,
    WasteCollectionUpdate,
    WasteSourceCreate,
)
from app.security import (
    assert_record_unit_access,
    enforce_unit_scope,
    get_current_user,
    log_audit,
    require_roles,
)
from app.services.analytics import compute_waste_summary, compute_yield_analytics
from app.services.reports import build_csv_bytes

router = APIRouter(prefix="/api/v1/waste", tags=["Coffee Waste & Substrates"])


def _next_code(db: Session, model, col, prefix: str) -> str:
    yr = date.today().year
    count = db.query(model).count() + 1
    code = f"{prefix}-{yr}-{count:03d}"
    while db.query(model).filter(col == code).first():
        count += 1
        code = f"{prefix}-{yr}-{count:03d}"
    return code


@router.get("/summary")
def waste_summary(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    return compute_waste_summary(db, scoped)


@router.get("/sources")
def list_waste_sources(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(WasteSource).order_by(WasteSource.code.asc()).all()
    return [
        {
            "id": w.id, "code": w.code, "name": w.name, "source_type": w.source_type,
            "location": w.location, "contact_ref": w.contact_ref, "is_active": w.is_active, "notes": w.notes,
        }
        for w in rows
    ]


@router.post("/sources", status_code=201)
def create_waste_source(
    payload: WasteSourceCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader"])),
    db: Session = Depends(get_db),
):
    if db.query(WasteSource).filter(WasteSource.code == payload.code).first():
        raise HTTPException(status_code=400, detail="Waste source code already exists.")
    ws = WasteSource(**payload.model_dump())
    db.add(ws)
    db.flush()
    log_audit(db, user, "CREATE_WASTE_SOURCE", "waste_source", ws.id, None, {"code": ws.code})
    db.commit()
    return {"id": ws.id, "code": ws.code, "name": ws.name}


@router.get("/formulations")
def list_formulations(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    forms = db.query(SubstrateFormulation).order_by(SubstrateFormulation.code.asc()).all()
    perf = compute_yield_analytics(db, scoped)["by_formulation"]
    perf_map = {p["formulation_code"]: p for p in perf}
    return [
        {
            "id": f.id,
            "code": f.code,
            "name": f.name,
            "description": f.description,
            "coffee_waste_pct": f.coffee_waste_pct,
            "maize_residue_pct": f.maize_residue_pct,
            "supplement_pct": f.supplement_pct,
            "other_pct": f.other_pct,
            "target_moisture_pct": f.target_moisture_pct,
            "total_dry_kg_ref": f.total_dry_kg_ref,
            "ingredients": f.ingredients_json,
            "is_illustrative": f.is_illustrative,
            "notes": f.notes,
            "performance": perf_map.get(f.code, {
                "batch_count": 0, "fresh_yield_kg": 0.0,
                "biological_efficiency_pct": 0.0, "contamination_pct": 0.0,
            }),
        }
        for f in forms
    ]


@router.post("/formulations", status_code=201)
def create_formulation(
    payload: FormulationCreate,
    user: User = Depends(require_roles(["admin", "technical_officer"])),
    db: Session = Depends(get_db),
):
    if db.query(SubstrateFormulation).filter(SubstrateFormulation.code == payload.code).first():
        raise HTTPException(status_code=400, detail="Formulation code already exists.")
    total_qty = sum(i.qty_kg for i in payload.ingredients)
    if total_qty <= 0:
        raise HTTPException(status_code=400, detail="Total ingredient quantity must be greater than zero.")
    ing_list = []
    coffee_kg = maize_kg = supp_kg = other_kg = 0.0
    for i in payload.ingredients:
        pct = round(i.qty_kg / total_qty * 100.0, 1)
        ing_list.append({"ingredient": i.ingredient, "qty_kg": i.qty_kg, "pct": pct, "category": i.category})
        if i.category == "coffee_waste":
            coffee_kg += i.qty_kg
        elif i.category == "maize_residue":
            maize_kg += i.qty_kg
        elif i.category == "supplement":
            supp_kg += i.qty_kg
        else:
            other_kg += i.qty_kg
    f = SubstrateFormulation(
        code=payload.code, name=payload.name, description=payload.description,
        coffee_waste_pct=round(coffee_kg / total_qty * 100.0, 1),
        maize_residue_pct=round(maize_kg / total_qty * 100.0, 1),
        supplement_pct=round(supp_kg / total_qty * 100.0, 1),
        other_pct=round(other_kg / total_qty * 100.0, 1),
        target_moisture_pct=payload.target_moisture_pct,
        total_dry_kg_ref=round(total_qty, 2),
        ingredients_json=ing_list,
        is_illustrative=payload.is_illustrative,
        notes=payload.notes,
        created_by_id=user.id,
    )
    db.add(f)
    db.flush()
    log_audit(db, user, "CREATE_FORMULATION", "substrate_formulation", f.id, None, {"code": f.code})
    db.commit()
    return {"id": f.id, "code": f.code, "name": f.name}


@router.get("/substrate-batches")
def list_substrate_batches(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(SubstrateBatch).order_by(SubstrateBatch.preparation_date.desc())
    if scoped is not None:
        q = q.filter(SubstrateBatch.unit_id == scoped)
    return [
        {
            "id": sb.id,
            "batch_code": sb.batch_code,
            "unit_id": sb.unit_id,
            "unit_name": sb.unit.name if sb.unit else "",
            "formulation_id": sb.formulation_id,
            "formulation_name": sb.formulation.name if sb.formulation else "Custom",
            "preparation_date": sb.preparation_date.isoformat(),
            "coffee_waste_kg": sb.coffee_waste_kg,
            "other_residue_kg": sb.other_residue_kg,
            "supplement_kg": sb.supplement_kg,
            "total_dry_kg": sb.total_dry_kg,
            "total_wet_kg": sb.total_wet_kg,
            "processing_method": sb.processing_method,
            "pasteurization_status": sb.pasteurization_status,
            "moisture_pct": sb.moisture_pct,
            "quantity_used_kg": sb.quantity_used_kg,
            "quantity_remaining_kg": sb.quantity_remaining_kg,
            "quantity_rejected_kg": sb.quantity_rejected_kg,
            "storage_condition": sb.storage_condition,
            "notes": sb.notes,
        }
        for sb in q.all()
    ]


@router.post("/substrate-batches", status_code=201)
def create_substrate_batch(
    payload: SubstrateBatchCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    unit_id = enforce_unit_scope(user, payload.unit_id)
    total_dry = round(payload.coffee_waste_kg + payload.other_residue_kg + payload.supplement_kg, 2)
    if total_dry <= 0:
        raise HTTPException(status_code=400, detail="Total dry substrate weight must be greater than zero.")
    code = payload.batch_code or _next_code(db, SubstrateBatch, SubstrateBatch.batch_code, "SUB")
    if db.query(SubstrateBatch).filter(SubstrateBatch.batch_code == code).first():
        raise HTTPException(status_code=400, detail="Substrate batch code already exists.")
    sb = SubstrateBatch(
        batch_code=code,
        unit_id=unit_id,
        formulation_id=payload.formulation_id,
        preparation_date=payload.preparation_date,
        coffee_waste_kg=payload.coffee_waste_kg,
        other_residue_kg=payload.other_residue_kg,
        supplement_kg=payload.supplement_kg,
        total_dry_kg=total_dry,
        total_wet_kg=payload.total_wet_kg,
        processing_method=payload.processing_method,
        pasteurization_status=payload.pasteurization_status,
        moisture_pct=payload.moisture_pct,
        quantity_used_kg=0.0,
        quantity_remaining_kg=max(0.0, total_dry - payload.quantity_rejected_kg),
        quantity_rejected_kg=payload.quantity_rejected_kg,
        storage_condition=payload.storage_condition,
        notes=payload.notes,
        recorded_by_id=user.id,
    )
    db.add(sb)
    db.flush()
    log_audit(db, user, "CREATE_SUBSTRATE_BATCH", "substrate_batch", sb.id, sb.unit_id, {"batch_code": code, "total_dry_kg": total_dry})
    db.commit()
    return {"id": sb.id, "batch_code": sb.batch_code, "total_dry_kg": sb.total_dry_kg}


@router.get("/collections")
def list_waste_collections(
    unit_id: Optional[int] = None,
    waste_type: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(WasteCollection).order_by(WasteCollection.collection_date.desc())
    if scoped is not None:
        q = q.filter(WasteCollection.unit_id == scoped)
    if waste_type:
        q = q.filter(WasteCollection.waste_type == waste_type)
    return [
        {
            "id": c.id,
            "record_code": c.record_code,
            "unit_id": c.unit_id,
            "unit_name": c.unit.name if c.unit else "",
            "waste_source_id": c.waste_source_id,
            "waste_source_name": c.waste_source.name if c.waste_source else c.supplier_label,
            "substrate_batch_id": c.substrate_batch_id,
            "substrate_batch_code": c.substrate_batch.batch_code if c.substrate_batch else None,
            "waste_type": c.waste_type,
            "collection_date": c.collection_date.isoformat(),
            "quantity_kg": c.quantity_kg,
            "quantity_used_kg": c.quantity_used_kg,
            "quantity_rejected_kg": c.quantity_rejected_kg,
            "quantity_remaining_kg": round(max(0.0, c.quantity_kg - c.quantity_used_kg - c.quantity_rejected_kg), 2),
            "moisture_condition": c.moisture_condition,
            "moisture_pct": c.moisture_pct,
            "supplier_label": c.supplier_label,
            "processing_method": c.processing_method,
            "storage_condition": c.storage_condition,
            "storage_location": c.storage_location,
            "notes": c.notes,
        }
        for c in q.all()
    ]


@router.post("/collections", status_code=201)
def create_waste_collection(
    payload: WasteCollectionCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    unit_id = enforce_unit_scope(user, payload.unit_id)
    if payload.quantity_used_kg + payload.quantity_rejected_kg > payload.quantity_kg:
        raise HTTPException(status_code=400, detail="Used + rejected quantity cannot exceed received quantity.")
    code = payload.record_code or _next_code(db, WasteCollection, WasteCollection.record_code, "WC")
    rec = WasteCollection(
        record_code=code,
        unit_id=unit_id,
        waste_source_id=payload.waste_source_id,
        substrate_batch_id=payload.substrate_batch_id,
        waste_type=payload.waste_type,
        collection_date=payload.collection_date,
        quantity_kg=payload.quantity_kg,
        quantity_used_kg=payload.quantity_used_kg,
        quantity_rejected_kg=payload.quantity_rejected_kg,
        moisture_condition=payload.moisture_condition,
        moisture_pct=payload.moisture_pct,
        supplier_label=payload.supplier_label,
        processing_method=payload.processing_method,
        storage_condition=payload.storage_condition,
        storage_location=payload.storage_location,
        notes=payload.notes,
        recorded_by_id=user.id,
    )
    db.add(rec)
    db.flush()
    log_audit(db, user, "CREATE_WASTE_COLLECTION", "waste_collection", rec.id, rec.unit_id, {"code": code, "qty_kg": payload.quantity_kg})
    db.commit()
    return {"id": rec.id, "record_code": rec.record_code}


@router.patch("/collections/{rec_id}")
def update_waste_collection(
    rec_id: int,
    payload: WasteCollectionUpdate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    rec = db.query(WasteCollection).filter(WasteCollection.id == rec_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Waste collection record not found.")
    assert_record_unit_access(user, rec.unit_id)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(rec, k, v)
    if rec.quantity_used_kg + rec.quantity_rejected_kg > rec.quantity_kg:
        raise HTTPException(status_code=400, detail="Used + rejected quantity cannot exceed received quantity.")
    log_audit(db, user, "UPDATE_WASTE_COLLECTION", "waste_collection", rec.id, rec.unit_id, updates)
    db.commit()
    return {"id": rec.id, "updated": True}


@router.get("/collections/export.csv")
def export_waste_csv(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = list_waste_collections(unit_id=unit_id, waste_type=None, user=user, db=db)
    headers = ["record_code", "unit_name", "collection_date", "waste_type", "supplier_label", "quantity_kg", "quantity_used_kg", "quantity_rejected_kg", "quantity_remaining_kg", "moisture_condition", "moisture_pct", "processing_method", "storage_condition", "substrate_batch_code"]
    rows = [[i[h] for h in headers] for i in items]
    return Response(
        content=build_csv_bytes(headers, rows),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="waste_collection_records.csv"'},
    )

