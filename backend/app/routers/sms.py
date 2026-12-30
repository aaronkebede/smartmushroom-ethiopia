from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ProductionBatch, SpentSubstrate, User
from app.schemas import SpentSubstrateCreate, SpentSubstrateUpdate
from app.security import (
    assert_record_unit_access,
    enforce_unit_scope,
    get_current_user,
    log_audit,
    require_roles,
)
from app.services.analytics import compute_sms_summary

router = APIRouter(prefix="/api/v1/sms", tags=["Spent Mushroom Substrate"])


@router.get("")
def list_sms(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(SpentSubstrate).order_by(SpentSubstrate.collection_date.desc())
    if scoped is not None:
        q = q.filter(SpentSubstrate.unit_id == scoped)
    return {
        "summary": compute_sms_summary(db, scoped),
        "records": [
            {
                "id": r.id,
                "batch_id": r.batch_id,
                "batch_code": r.batch.batch_code if r.batch else "",
                "unit_id": r.unit_id,
                "unit_name": r.unit.name if r.unit else "",
                "quantity_generated_kg": r.quantity_generated_kg,
                "collection_date": r.collection_date.isoformat(),
                "storage_method": r.storage_method,
                "composting_method": r.composting_method,
                "reuse_destination": r.reuse_destination,
                "quality_status": r.quality_status,
                "ph_value": r.ph_value,
                "moisture_pct": r.moisture_pct,
                "maturity_visual_ok": r.maturity_visual_ok,
                "quality_assessor": r.quality_assessor,
                "quality_assessed_at": r.quality_assessed_at.isoformat() if r.quality_assessed_at else None,
                "quality_notes": r.quality_notes,
                "quantity_reused_kg": r.quantity_reused_kg,
                "quantity_discarded_kg": r.quantity_discarded_kg,
                "final_status": r.final_status,
                "notes": r.notes,
            }
            for r in q.all()
        ],
    }


@router.post("", status_code=201)
def create_sms(
    payload: SpentSubstrateCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    batch = db.query(ProductionBatch).filter(ProductionBatch.id == payload.batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Production batch not found.")
    assert_record_unit_access(user, batch.unit_id)

    rec = SpentSubstrate(
        batch_id=batch.id,
        unit_id=batch.unit_id,
        quantity_generated_kg=payload.quantity_generated_kg,
        collection_date=payload.collection_date,
        storage_method=payload.storage_method,
        composting_method=payload.composting_method,
        reuse_destination=payload.reuse_destination,
        quality_status="pending_assessment",  # Never auto-classified as safe fertilizer!
        final_status="pending_assessment",
        notes=payload.notes,
        recorded_by_id=user.id,
    )
    db.add(rec)
    db.flush()
    log_audit(db, user, "CREATE_SMS", "spent_substrate", rec.id, batch.unit_id, {"batch": batch.batch_code, "qty_kg": payload.quantity_generated_kg})
    db.commit()
    return {"id": rec.id, "quality_status": rec.quality_status, "final_status": rec.final_status}


@router.patch("/{sms_id}")
def update_sms(
    sms_id: int,
    payload: SpentSubstrateUpdate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader"])),
    db: Session = Depends(get_db),
):
    rec = db.query(SpentSubstrate).filter(SpentSubstrate.id == sms_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Spent substrate record not found.")
    assert_record_unit_access(user, rec.unit_id)

    updates = payload.model_dump(exclude_unset=True)

    # Guardrail: agricultural reuse requires completed quality & maturity approval!
    target_reused = updates.get("quantity_reused_kg", rec.quantity_reused_kg)
    target_quality = updates.get("quality_status", rec.quality_status)
    if target_reused > 0 and target_quality != "approved":
        raise HTTPException(
            status_code=400,
            detail="Spent substrate must pass quality and maturity assessment ('approved') before recording agricultural reuse.",
        )

    target_discarded = updates.get("quantity_discarded_kg", rec.quantity_discarded_kg)
    if target_reused + target_discarded > rec.quantity_generated_kg:
        raise HTTPException(
            status_code=400,
            detail="Reused + discarded quantity cannot exceed total generated spent substrate.",
        )

    if "quality_status" in updates and updates["quality_status"] in ("approved", "quarantined", "rejected"):
        rec.quality_assessor = user.full_name
        rec.quality_assessed_at = datetime.now(timezone.utc)
        if updates["quality_status"] == "approved" and "final_status" not in updates:
            updates["final_status"] = "approved_for_reuse" if target_reused == 0 else "reused"
        elif updates["quality_status"] in ("quarantined", "rejected") and "final_status" not in updates:
            updates["final_status"] = "quarantined" if updates["quality_status"] == "quarantined" else "discarded"

    for k, v in updates.items():
        setattr(rec, k, v)

    log_audit(db, user, "UPDATE_SMS", "spent_substrate", rec.id, rec.unit_id, updates)
    db.commit()
    return {"id": rec.id, "quality_status": rec.quality_status, "final_status": rec.final_status}

