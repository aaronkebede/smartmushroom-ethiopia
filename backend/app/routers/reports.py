from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ProductionUnit, Report, Training, User, WasteBaseline
from app.schemas import BaselineCreate, ReportGenerateRequest, TrainingCreate
from app.security import (
    enforce_unit_scope,
    get_current_user,
    log_audit,
    require_roles,
)
from app.services.analytics import (
    compute_dashboard,
    compute_environmental_indicators,
    compute_finance_summary,
    compute_yield_analytics,
    get_data_provenance,
)
from app.services.reports import build_csv_bytes, build_project_report_pdf

router = APIRouter(prefix="/api/v1", tags=["Dashboard, Environmental Impact & Reports"])


@router.get("/dashboard")
def get_dashboard(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    return compute_dashboard(db, scoped)


@router.get("/environmental/indicators")
def get_environmental_indicators(
    unit_id: Optional[int] = None,
    period_start: Optional[date] = None,
    period_end: Optional[date] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    return {
        "provenance": get_data_provenance(db),
        **compute_environmental_indicators(db, scoped, period_start, period_end),
    }


@router.get("/environmental/training")
def list_training(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(Training).order_by(Training.session_date.desc())
    if scoped is not None:
        q = q.filter(Training.unit_id == scoped)
    return [
        {
            "id": t.id,
            "session_code": t.session_code,
            "unit_id": t.unit_id,
            "unit_name": t.unit.name if t.unit else "",
            "title": t.title,
            "session_date": t.session_date.isoformat(),
            "topic": t.topic,
            "facilitator": t.facilitator,
            "women_count": t.women_count,
            "youth_count": t.youth_count,
            "men_count": t.men_count,
            "total_participants": t.total_participants,
            "location": t.location,
            "notes": t.notes,
        }
        for t in q.all()
    ]


@router.post("/environmental/training", status_code=201)
def create_training(
    payload: TrainingCreate,
    user: User = Depends(require_roles(["admin", "project_manager", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    unit_id = enforce_unit_scope(user, payload.unit_id)
    yr = payload.session_date.year
    cnt = db.query(Training).count() + 1
    code = f"TRN-{yr}-{cnt:03d}"
    while db.query(Training).filter(Training.session_code == code).first():
        cnt += 1
        code = f"TRN-{yr}-{cnt:03d}"
    total = payload.women_count + payload.youth_count + payload.men_count
    t = Training(
        session_code=code,
        unit_id=unit_id,
        title=payload.title,
        session_date=payload.session_date,
        topic=payload.topic,
        facilitator=payload.facilitator,
        women_count=payload.women_count,
        youth_count=payload.youth_count,
        men_count=payload.men_count,
        total_participants=total,
        location=payload.location,
        notes=payload.notes,
        recorded_by_id=user.id,
    )
    db.add(t)
    db.flush()
    log_audit(db, user, "CREATE_TRAINING", "training", t.id, t.unit_id, {"code": code, "total": total})
    db.commit()
    return {"id": t.id, "session_code": t.session_code, "total_participants": total}


@router.get("/environmental/baselines")
def list_baselines(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(WasteBaseline).order_by(WasteBaseline.baseline_date.desc()).all()
    return [
        {
            "id": b.id,
            "unit_id": b.unit_id,
            "baseline_date": b.baseline_date.isoformat(),
            "unmanaged_waste_kg_per_month": b.unmanaged_waste_kg_per_month,
            "evidence_source": b.evidence_source,
            "verified": b.verified,
            "notes": b.notes,
        }
        for b in rows
    ]


@router.post("/environmental/baselines", status_code=201)
def create_baseline(
    payload: BaselineCreate,
    user: User = Depends(require_roles(["admin", "project_manager", "technical_officer"])),
    db: Session = Depends(get_db),
):
    b = WasteBaseline(**payload.model_dump(), updated_by_id=user.id)
    db.add(b)
    db.flush()
    log_audit(db, user, "CREATE_BASELINE", "waste_baseline", b.id, b.unit_id, {"verified": b.verified})
    db.commit()
    return {"id": b.id, "verified": b.verified}


@router.get("/reports")
def list_reports(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(Report).order_by(Report.created_at.desc())
    if scoped is not None:
        q = q.filter((Report.unit_id == scoped) | (Report.unit_id.is_(None)))
    unit_lookup = {u.id: u.name for u in db.query(ProductionUnit).all()}
    return [
        {
            "id": r.id,
            "report_code": r.report_code,
            "report_type": r.report_type,
            "title": r.title,
            "period_start": r.period_start.isoformat(),
            "period_end": r.period_end.isoformat(),
            "unit_id": r.unit_id,
            "unit_name": unit_lookup.get(r.unit_id) if r.unit_id else "Project-Wide (All Units)",
            "summary": r.summary_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in q.all()
    ]


@router.post("/reports/generate", status_code=201)
def generate_report(
    payload: ReportGenerateRequest,
    user: User = Depends(require_roles(["admin", "project_manager", "technical_officer", "community_leader"])),
    db: Session = Depends(get_db),
):
    if payload.period_end < payload.period_start:
        raise HTTPException(status_code=400, detail="End date must be on or after start date.")
    scoped = enforce_unit_scope(user, payload.unit_id)
    cnt = db.query(Report).count() + 1
    code = f"RPT-{payload.period_end.strftime('%Y%m')}-{cnt:03d}"
    while db.query(Report).filter(Report.report_code == code).first():
        cnt += 1
        code = f"RPT-{payload.period_end.strftime('%Y%m')}-{cnt:03d}"

    title = payload.title or f"{payload.report_type.title()} Performance & Impact Report ({payload.period_start} to {payload.period_end})"
    summary = {
        "provenance": get_data_provenance(db),
        "environmental": compute_environmental_indicators(db, scoped, payload.period_start, payload.period_end),
        "production": compute_yield_analytics(db, scoped),
        "finance": compute_finance_summary(db, scoped),
    }
    r = Report(
        report_code=code,
        report_type=payload.report_type,
        title=title,
        period_start=payload.period_start,
        period_end=payload.period_end,
        unit_id=scoped,
        summary_json=summary,
        generated_by_id=user.id,
    )
    db.add(r)
    db.flush()
    log_audit(db, user, "GENERATE_REPORT", "report", r.id, scoped, {"code": code, "type": payload.report_type})
    db.commit()
    return {"id": r.id, "report_code": r.report_code, "title": r.title, "summary": summary}


@router.get("/reports/{report_id}/export.csv")
def export_report_csv(
    report_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = db.query(Report).filter(Report.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found.")
    env_indicators = (r.summary_json or {}).get("environmental", {}).get("indicators", [])
    headers = ["report_code", "indicator_number", "indicator_label", "value", "unit", "detail"]
    rows = [
        [r.report_code, i["number"], i["label"], i["value"], i["unit"], i.get("detail", "")]
        for i in env_indicators
    ]
    return Response(
        content=build_csv_bytes(headers, rows),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{r.report_code}.csv"'},
    )


@router.get("/reports/{report_id}/export.pdf")
def export_report_pdf(
    report_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = db.query(Report).filter(Report.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found.")
    unit_name = "Project-Wide (All Units)"
    if r.unit_id:
        u = db.query(ProductionUnit).filter(ProductionUnit.id == r.unit_id).first()
        unit_name = u.name if u else f"Unit {r.unit_id}"
    pdf_bytes = build_project_report_pdf(
        report_title=r.title,
        report_code=r.report_code,
        period_label=f"{r.period_start} to {r.period_end}",
        scope_label=unit_name,
        summary=r.summary_json or {},
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{r.report_code}.pdf"'},
    )

