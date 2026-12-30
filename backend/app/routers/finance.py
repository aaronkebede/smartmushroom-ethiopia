from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Expense, ProductionBatch, Sale, User
from app.schemas import ExpenseCreate, SaleCreate
from app.security import (
    enforce_unit_scope,
    get_current_user,
    log_audit,
    require_roles,
)
from app.services.analytics import compute_finance_summary
from app.services.reports import build_csv_bytes

router = APIRouter(prefix="/api/v1/finance", tags=["Market & Enterprise"])


def _next_code(db: Session, model, col, prefix: str) -> str:
    yr = date.today().year
    n = db.query(model).count() + 1
    code = f"{prefix}-{yr}-{n:03d}"
    while db.query(model).filter(col == code).first():
        n += 1
        code = f"{prefix}-{yr}-{n:03d}"
    return code


@router.get("/summary")
def finance_summary(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    return compute_finance_summary(db, scoped)


@router.get("/sales")
def list_sales(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(Sale).order_by(Sale.sale_date.desc())
    if scoped is not None:
        q = q.filter(Sale.unit_id == scoped)
    batch_lookup = {b.id: b.batch_code for b in db.query(ProductionBatch).all()}
    return [
        {
            "id": s.id,
            "sale_code": s.sale_code,
            "batch_id": s.batch_id,
            "batch_code": batch_lookup.get(s.batch_id) if s.batch_id else None,
            "unit_id": s.unit_id,
            "unit_name": s.unit.name if s.unit else "",
            "product_name": s.product_name,
            "product_type": s.product_type,
            "sale_date": s.sale_date.isoformat(),
            "harvest_qty_ref_kg": s.harvest_qty_ref_kg,
            "quantity_sold_kg": s.quantity_sold_kg,
            "quantity_retained_kg": s.quantity_retained_kg,
            "quantity_spoiled_kg": s.quantity_spoiled_kg,
            "unit_price_etb": s.unit_price_etb,
            "revenue_etb": s.revenue_etb,
            "buyer_name": s.buyer_name,
            "buyer_type": s.buyer_type,
            "notes": s.notes,
        }
        for s in q.all()
    ]


@router.post("/sales", status_code=201)
def create_sale(
    payload: SaleCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    unit_id = enforce_unit_scope(user, payload.unit_id)
    code = _next_code(db, Sale, Sale.sale_code, "SAL")
    revenue = round(payload.quantity_sold_kg * payload.unit_price_etb, 2)
    sale = Sale(
        sale_code=code,
        batch_id=payload.batch_id,
        unit_id=unit_id,
        product_name=payload.product_name,
        product_type=payload.product_type,
        sale_date=payload.sale_date,
        harvest_qty_ref_kg=payload.harvest_qty_ref_kg,
        quantity_sold_kg=payload.quantity_sold_kg,
        quantity_retained_kg=payload.quantity_retained_kg,
        quantity_spoiled_kg=payload.quantity_spoiled_kg,
        unit_price_etb=payload.unit_price_etb,
        revenue_etb=revenue,
        buyer_name=payload.buyer_name,
        buyer_type=payload.buyer_type,
        notes=payload.notes,
        recorded_by_id=user.id,
    )
    db.add(sale)
    db.flush()
    log_audit(db, user, "CREATE_SALE", "sale", sale.id, sale.unit_id, {"code": code, "revenue_etb": revenue})
    db.commit()
    return {"id": sale.id, "sale_code": sale.sale_code, "revenue_etb": sale.revenue_etb}


@router.get("/expenses")
def list_expenses(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped = enforce_unit_scope(user, unit_id)
    q = db.query(Expense).order_by(Expense.expense_date.desc())
    if scoped is not None:
        q = q.filter(Expense.unit_id == scoped)
    batch_lookup = {b.id: b.batch_code for b in db.query(ProductionBatch).all()}
    return [
        {
            "id": e.id,
            "expense_code": e.expense_code,
            "batch_id": e.batch_id,
            "batch_code": batch_lookup.get(e.batch_id) if e.batch_id else None,
            "unit_id": e.unit_id,
            "unit_name": e.unit.name if e.unit else "",
            "expense_date": e.expense_date.isoformat(),
            "category": e.category,
            "cost_type": e.cost_type,
            "description": e.description,
            "amount_etb": e.amount_etb,
            "receipt_ref": e.receipt_ref,
        }
        for e in q.all()
    ]


@router.post("/expenses", status_code=201)
def create_expense(
    payload: ExpenseCreate,
    user: User = Depends(require_roles(["admin", "technical_officer", "community_leader", "data_entry"])),
    db: Session = Depends(get_db),
):
    unit_id = enforce_unit_scope(user, payload.unit_id)
    code = _next_code(db, Expense, Expense.expense_code, "EXP")
    exp = Expense(
        expense_code=code,
        batch_id=payload.batch_id,
        unit_id=unit_id,
        expense_date=payload.expense_date,
        category=payload.category,
        cost_type=payload.cost_type,
        description=payload.description,
        amount_etb=payload.amount_etb,
        receipt_ref=payload.receipt_ref,
        recorded_by_id=user.id,
    )
    db.add(exp)
    db.flush()
    log_audit(db, user, "CREATE_EXPENSE", "expense", exp.id, exp.unit_id, {"code": code, "amount_etb": payload.amount_etb})
    db.commit()
    return {"id": exp.id, "expense_code": exp.expense_code}


@router.get("/sales/export.csv")
def export_sales_csv(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = list_sales(unit_id=unit_id, user=user, db=db)
    headers = ["sale_code", "sale_date", "unit_name", "batch_code", "product_name", "quantity_sold_kg", "quantity_retained_kg", "quantity_spoiled_kg", "unit_price_etb", "revenue_etb", "buyer_name", "buyer_type"]
    rows = [[i[h] for h in headers] for i in items]
    return Response(
        content=build_csv_bytes(headers, rows),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="sales_records.csv"'},
    )


@router.get("/expenses/export.csv")
def export_expenses_csv(
    unit_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = list_expenses(unit_id=unit_id, user=user, db=db)
    headers = ["expense_code", "expense_date", "unit_name", "batch_code", "category", "cost_type", "description", "amount_etb", "receipt_ref"]
    rows = [[i[h] for h in headers] for i in items]
    return Response(
        content=build_csv_bytes(headers, rows),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="expense_records.csv"'},
    )

