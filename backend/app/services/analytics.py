from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    Alert,
    ContaminationRecord,
    Expense,
    HarvestRecord,
    ProductionBatch,
    ProductionUnit,
    STAGE_NAMES,
    Sale,
    Sensor,
    SensorReading,
    SpentSubstrate,
    SubstrateBatch,
    SubstrateFormulation,
    SystemMeta,
    Training,
    WasteBaseline,
    WasteCollection,
    WasteSource,
)
from app.services.alerts import compute_sensor_online

COFFEE_TYPES = {"coffee_husk", "coffee_parchment", "coffee_pulp"}


def _r(val: float, digits: int = 2) -> float:
    return round(float(val or 0.0), digits)


def get_data_provenance(db: Session) -> dict:
    meta = db.query(SystemMeta).filter(SystemMeta.key == "data_mode").first()
    mode = meta.value if meta else "empty"
    return {
        "mode": mode,
        "is_illustrative_seed": mode == "demo_seed",
        "label": (
            "Illustrative Demonstration Seed Data (proposal prototype)"
            if mode == "demo_seed"
            else "Live Operational Records"
        ),
    }


def compute_waste_summary(db: Session, unit_id: Optional[int] = None) -> dict:
    q = db.query(WasteCollection)
    sq = db.query(SubstrateBatch)
    if unit_id is not None:
        q = q.filter(WasteCollection.unit_id == unit_id)
        sq = sq.filter(SubstrateBatch.unit_id == unit_id)

    collections = q.all()
    sub_batches = sq.all()

    coffee_received = 0.0
    coffee_used = 0.0
    other_received = 0.0
    other_used = 0.0
    rejected = 0.0
    by_type: dict[str, float] = defaultdict(float)

    for c in collections:
        by_type[c.waste_type] += c.quantity_kg
        rejected += c.quantity_rejected_kg
        if c.waste_type in COFFEE_TYPES:
            coffee_received += c.quantity_kg
            coffee_used += c.quantity_used_kg
        else:
            other_received += c.quantity_kg
            other_used += c.quantity_used_kg

    total_received = coffee_received + other_received
    total_used = coffee_used + other_used
    remaining = max(0.0, total_received - total_used - rejected)
    substrate_prepared = sum(sb.total_dry_kg for sb in sub_batches)
    substrate_used = sum(sb.quantity_used_kg for sb in sub_batches)
    substrate_remaining = sum(sb.quantity_remaining_kg for sb in sub_batches)
    substrate_rejected = sum(sb.quantity_rejected_kg for sb in sub_batches)

    return {
        "total_coffee_waste_received_kg": _r(coffee_received),
        "total_coffee_waste_used_kg": _r(coffee_used),
        "total_other_residues_received_kg": _r(other_received),
        "total_other_residues_used_kg": _r(other_used),
        "total_waste_received_kg": _r(total_received),
        "total_waste_used_kg": _r(total_used),
        "total_substrate_prepared_kg": _r(substrate_prepared),
        "total_substrate_used_kg": _r(substrate_used),
        "total_substrate_remaining_kg": _r(substrate_remaining),
        "quantity_remaining_in_storage_kg": _r(remaining),
        "quantity_rejected_or_discarded_kg": _r(rejected + substrate_rejected),
        "by_waste_type": [{"waste_type": k, "quantity_kg": _r(v)} for k, v in sorted(by_type.items())],
        "collection_count": len(collections),
        "substrate_batch_count": len(sub_batches),
    }


def compute_batch_metrics(db: Session, batch: ProductionBatch) -> dict:
    fresh_yield = sum(h.fresh_yield_kg for h in batch.harvests)
    contam_bags = sum(c.affected_bags for c in batch.contaminations if c.record_type == "contamination")
    loss_kg = sum(c.loss_kg for c in batch.contaminations)
    dry_kg = batch.substrate_dry_kg or 0.0
    be_pct = (fresh_yield / dry_kg * 100.0) if dry_kg > 0 else 0.0
    yield_per_dry_kg = (fresh_yield / dry_kg) if dry_kg > 0 else 0.0
    contam_pct = (contam_bags / batch.total_bags * 100.0) if batch.total_bags > 0 else 0.0
    total_potential = fresh_yield + loss_kg
    loss_pct = (loss_kg / total_potential * 100.0) if total_potential > 0 else 0.0

    start = batch.inoculation_date or batch.substrate_prep_date
    end = batch.completion_date or (
        max((h.harvest_date for h in batch.harvests), default=None) if batch.status == "completed" else None
    )
    cycle_days = (end - start).days if (start and end and end >= start) else None

    return {
        "batch_id": batch.id,
        "batch_code": batch.batch_code,
        "unit_id": batch.unit_id,
        "unit_name": batch.unit.name if batch.unit else f"Unit {batch.unit_id}",
        "formulation_id": batch.formulation_id,
        "formulation_code": batch.formulation.code if batch.formulation else None,
        "formulation_name": batch.formulation.name if batch.formulation else "Unassigned",
        "strain": batch.strain,
        "status": batch.status,
        "current_stage": batch.current_stage,
        "current_stage_name": STAGE_NAMES.get(batch.current_stage, f"Stage {batch.current_stage}"),
        "substrate_dry_kg": _r(dry_kg),
        "total_bags": batch.total_bags,
        "fresh_yield_kg": _r(fresh_yield),
        "yield_per_dry_kg": _r(yield_per_dry_kg, 3),
        "biological_efficiency_pct": _r(be_pct, 1),
        "contaminated_bags": contam_bags,
        "contamination_pct": _r(contam_pct, 1),
        "loss_kg": _r(loss_kg),
        "loss_pct": _r(loss_pct, 1),
        "cycle_duration_days": cycle_days,
        "harvest_count": len(batch.harvests),
    }


def compute_yield_analytics(db: Session, unit_id: Optional[int] = None) -> dict:
    bq = db.query(ProductionBatch)
    if unit_id is not None:
        bq = bq.filter(ProductionBatch.unit_id == unit_id)
    batches = bq.order_by(ProductionBatch.created_at.desc()).all()

    metrics_list = [compute_batch_metrics(db, b) for b in batches]
    total_yield = sum(m["fresh_yield_kg"] for m in metrics_list)
    total_dry = sum(m["substrate_dry_kg"] for m in metrics_list)
    total_bags = sum(m["total_bags"] for m in metrics_list)
    total_contam_bags = sum(m["contaminated_bags"] for m in metrics_list)
    total_loss_kg = sum(m["loss_kg"] for m in metrics_list)
    harvested_batches = [m for m in metrics_list if m["fresh_yield_kg"] > 0]
    avg_yield = (total_yield / len(harvested_batches)) if harvested_batches else 0.0
    overall_be = (total_yield / total_dry * 100.0) if total_dry > 0 else 0.0
    # BE across batches that actually reached harvesting gives clearer insight alongside overall BE
    active_harvest_dry = sum(m["substrate_dry_kg"] for m in harvested_batches)
    harvested_be = (total_yield / active_harvest_dry * 100.0) if active_harvest_dry > 0 else 0.0
    avg_yield_per_dry = (total_yield / total_dry) if total_dry > 0 else 0.0
    contam_rate = (total_contam_bags / total_bags * 100.0) if total_bags > 0 else 0.0
    loss_denom = total_yield + total_loss_kg
    loss_rate = (total_loss_kg / loss_denom * 100.0) if loss_denom > 0 else 0.0
    durations = [m["cycle_duration_days"] for m in metrics_list if m["cycle_duration_days"] is not None]
    avg_cycle = (sum(durations) / len(durations)) if durations else None

    # Group by formulation
    by_form: dict[str, dict] = {}
    for m in metrics_list:
        key = m["formulation_code"] or "NONE"
        if key not in by_form:
            by_form[key] = {
                "formulation_code": key,
                "formulation_name": m["formulation_name"],
                "batch_count": 0,
                "harvested_batch_count": 0,
                "substrate_dry_kg": 0.0,
                "harvested_dry_kg": 0.0,
                "fresh_yield_kg": 0.0,
                "contaminated_bags": 0,
                "total_bags": 0,
                "loss_kg": 0.0,
            }
        g = by_form[key]
        g["batch_count"] += 1
        g["substrate_dry_kg"] += m["substrate_dry_kg"]
        g["fresh_yield_kg"] += m["fresh_yield_kg"]
        if m["fresh_yield_kg"] > 0:
            g["harvested_batch_count"] += 1
            g["harvested_dry_kg"] += m["substrate_dry_kg"]
        g["contaminated_bags"] += m["contaminated_bags"]
        g["total_bags"] += m["total_bags"]
        g["loss_kg"] += m["loss_kg"]

    by_formulation = []
    for g in by_form.values():
        denom = g["harvested_dry_kg"] if g["harvested_dry_kg"] > 0 else g["substrate_dry_kg"]
        be = (g["fresh_yield_kg"] / denom * 100.0) if denom > 0 else 0.0
        by_formulation.append({
            "formulation_code": g["formulation_code"],
            "formulation_name": g["formulation_name"],
            "batch_count": g["batch_count"],
            "substrate_dry_kg": _r(g["substrate_dry_kg"]),
            "fresh_yield_kg": _r(g["fresh_yield_kg"]),
            "biological_efficiency_pct": _r(be, 1),
            "avg_yield_per_batch_kg": _r(g["fresh_yield_kg"] / g["harvested_batch_count"] if g["harvested_batch_count"] else 0.0),
            "contamination_pct": _r(g["contaminated_bags"] / g["total_bags"] * 100.0 if g["total_bags"] else 0.0, 1),
        })
    by_formulation.sort(key=lambda x: x["biological_efficiency_pct"], reverse=True)

    # Group by unit
    by_u: dict[int, dict] = {}
    for m in metrics_list:
        uid = m["unit_id"]
        if uid not in by_u:
            by_u[uid] = {
                "unit_id": uid,
                "unit_name": m["unit_name"],
                "batch_count": 0,
                "harvested_dry_kg": 0.0,
                "substrate_dry_kg": 0.0,
                "fresh_yield_kg": 0.0,
                "contaminated_bags": 0,
                "total_bags": 0,
                "loss_kg": 0.0,
            }
        u = by_u[uid]
        u["batch_count"] += 1
        u["substrate_dry_kg"] += m["substrate_dry_kg"]
        u["fresh_yield_kg"] += m["fresh_yield_kg"]
        if m["fresh_yield_kg"] > 0:
            u["harvested_dry_kg"] += m["substrate_dry_kg"]
        u["contaminated_bags"] += m["contaminated_bags"]
        u["total_bags"] += m["total_bags"]
        u["loss_kg"] += m["loss_kg"]

    by_unit = []
    for u in by_u.values():
        denom = u["harvested_dry_kg"] if u["harvested_dry_kg"] > 0 else u["substrate_dry_kg"]
        by_unit.append({
            "unit_id": u["unit_id"],
            "unit_name": u["unit_name"],
            "batch_count": u["batch_count"],
            "substrate_dry_kg": _r(u["substrate_dry_kg"]),
            "fresh_yield_kg": _r(u["fresh_yield_kg"]),
            "biological_efficiency_pct": _r(u["fresh_yield_kg"] / denom * 100.0 if denom > 0 else 0.0, 1),
            "contamination_pct": _r(u["contaminated_bags"] / u["total_bags"] * 100.0 if u["total_bags"] else 0.0, 1),
            "loss_kg": _r(u["loss_kg"]),
        })

    # Rule-based advisory recommendations
    recommendations = []
    if by_formulation and by_formulation[0]["fresh_yield_kg"] > 0:
        top = by_formulation[0]
        recommendations.append({
            "type": "formulation",
            "severity": "info",
            "title": f"Top-performing formulation: {top['formulation_name']}",
            "detail": (
                f"Achieved {top['biological_efficiency_pct']}% biological efficiency "
                f"({top['fresh_yield_kg']} kg fresh yield across {top['batch_count']} batch(es)) "
                f"with {top['contamination_pct']}% bag contamination."
            ),
        })

    # Repeated unsuitable environmental conditions (past 7 days)
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    aq = db.query(Alert).filter(
        Alert.created_at >= week_ago,
        Alert.alert_type.in_(["humidity_low", "humidity_high", "temperature_high", "temperature_low", "co2_high"]),
    )
    if unit_id is not None:
        aq = aq.filter(Alert.unit_id == unit_id)
    recent_alerts = aq.all()
    alert_counts: dict[tuple[int, str], int] = defaultdict(int)
    for a in recent_alerts:
        alert_counts[(a.unit_id, a.alert_type)] += 1
    unit_lookup = {u.id: u.name for u in db.query(ProductionUnit).all()}
    for (uid, atype), cnt in sorted(alert_counts.items(), key=lambda kv: -kv[1]):
        if cnt >= 3:
            recommendations.append({
                "type": "environment",
                "severity": "warning",
                "title": f"Repeated {atype.replace('_', ' ')} events at {unit_lookup.get(uid, f'Unit {uid}')}",
                "detail": (
                    f"{cnt} alerts logged over the past 7 days. Review stage threshold compliance, "
                    "humidification schedule, shading, or passive ventilation during peak afternoon hours."
                ),
            })

    if contam_rate > 10.0:
        recommendations.append({
            "type": "hygiene",
            "severity": "warning",
            "title": f"Elevated contamination rate ({contam_rate:.1f}%)",
            "detail": "Audit pasteurization duration/temperature, spawn handling hygiene, and isolate affected bags promptly.",
        })

    # Future ML Readiness metrics (strictly transparent — no fake predictions!)
    completed_batches_count = sum(1 for m in metrics_list if m["status"] == "completed")
    sensor_reading_count = db.query(func.count(SensorReading.id))
    if unit_id is not None:
        sensor_reading_count = sensor_reading_count.filter(SensorReading.unit_id == unit_id)
    total_sensor_rows = int(sensor_reading_count.scalar() or 0)

    return {
        "total_fresh_yield_kg": _r(total_yield),
        "total_substrate_dry_kg": _r(total_dry),
        "average_yield_per_harvested_batch_kg": _r(avg_yield),
        "yield_per_kg_dry_substrate": _r(avg_yield_per_dry, 3),
        "overall_biological_efficiency_pct": _r(overall_be, 1),
        "harvested_batches_biological_efficiency_pct": _r(harvested_be, 1),
        "contamination_pct": _r(contam_rate, 1),
        "total_contaminated_bags": total_contam_bags,
        "total_loss_kg": _r(total_loss_kg),
        "production_loss_pct": _r(loss_rate, 1),
        "average_cycle_duration_days": _r(avg_cycle, 1) if avg_cycle is not None else None,
        "total_batches": len(metrics_list),
        "active_batches": sum(1 for m in metrics_list if m["status"] == "active"),
        "completed_batches": completed_batches_count,
        "by_batch": metrics_list,
        "by_formulation": by_formulation,
        "by_unit": by_unit,
        "recommendations": recommendations,
        "ml_readiness": {
            "status": "Phase 2 Roadmap — Rule-based analytics active",
            "disclaimer": (
                "No predictive ML model is trained or claimed yet. Machine-learning yield and contamination "
                "models will only be trained and validated after sufficient real pilot production data are collected."
            ),
            "completed_batches_current": completed_batches_count,
            "completed_batches_target": 50,
            "sensor_readings_current": total_sensor_rows,
            "sensor_readings_target": 25000,
            "planned_inputs": [
                "Coffee waste percentage",
                "Maize residue percentage",
                "Other substrate ingredients",
                "Moisture content (%)",
                "Incubation temperature (°C)",
                "Fruiting temperature (°C)",
                "Relative humidity (%)",
                "Production duration (days)",
                "Strain type",
                "Contamination history",
            ],
            "planned_outputs": [
                "Predicted fresh mushroom yield (kg)",
                "Expected biological efficiency (%)",
                "Potential contamination risk tier",
                "Suggested environmental adjustments",
            ],
        },
    }


def compute_sms_summary(db: Session, unit_id: Optional[int] = None) -> dict:
    q = db.query(SpentSubstrate)
    if unit_id is not None:
        q = q.filter(SpentSubstrate.unit_id == unit_id)
    rows = q.all()
    return {
        "total_generated_kg": _r(sum(r.quantity_generated_kg for r in rows)),
        "total_reused_kg": _r(sum(r.quantity_reused_kg for r in rows)),
        "total_discarded_kg": _r(sum(r.quantity_discarded_kg for r in rows)),
        "pending_assessment_kg": _r(
            sum(r.quantity_generated_kg for r in rows if r.quality_status == "pending_assessment")
        ),
        "approved_kg": _r(
            sum(r.quantity_generated_kg for r in rows if r.quality_status == "approved")
        ),
        "quarantined_kg": _r(
            sum(r.quantity_generated_kg for r in rows if r.quality_status in ("quarantined", "rejected"))
        ),
        "record_count": len(rows),
        "reuse_safety_notice": (
            "Spent mushroom substrate is NOT automatically classified as safe fertilizer. "
            "Quality and maturity assessments (pH, moisture, visual check) must be completed before agricultural application."
        ),
    }


def compute_finance_summary(db: Session, unit_id: Optional[int] = None) -> dict:
    sq = db.query(Sale)
    eq = db.query(Expense)
    hq = db.query(HarvestRecord)
    bq = db.query(ProductionBatch)
    if unit_id is not None:
        sq = sq.filter(Sale.unit_id == unit_id)
        eq = eq.filter(Expense.unit_id == unit_id)
        hq = hq.filter(HarvestRecord.unit_id == unit_id)
        bq = bq.filter(ProductionBatch.unit_id == unit_id)

    sales = sq.all()
    expenses = eq.all()
    harvests = hq.all()
    batches = bq.all()

    total_harvested = sum(h.fresh_yield_kg for h in harvests)
    total_sold = sum(s.quantity_sold_kg for s in sales)
    total_retained = sum(s.quantity_retained_kg for s in sales)
    total_spoiled = sum(s.quantity_spoiled_kg for s in sales)
    unsold_kg = max(0.0, total_harvested - total_sold - total_retained - total_spoiled)

    total_revenue = sum(s.revenue_etb for s in sales)
    total_expenses = sum(e.amount_etb for e in expenses)
    variable_costs = sum(e.amount_etb for e in expenses if e.cost_type == "variable")
    fixed_costs = sum(e.amount_etb for e in expenses if e.cost_type == "fixed")
    gross_margin_etb = total_revenue - total_expenses
    gross_margin_pct = (gross_margin_etb / total_revenue * 100.0) if total_revenue > 0 else 0.0
    avg_price = (total_revenue / total_sold) if total_sold > 0 else 0.0

    # Per-batch financial breakdown
    batch_rev: dict[int, float] = defaultdict(float)
    batch_sold: dict[int, float] = defaultdict(float)
    for s in sales:
        if s.batch_id:
            batch_rev[s.batch_id] += s.revenue_etb
            batch_sold[s.batch_id] += s.quantity_sold_kg
    batch_cost: dict[int, float] = defaultdict(float)
    for e in expenses:
        if e.batch_id:
            batch_cost[e.batch_id] += e.amount_etb

    per_batch = []
    for b in batches:
        rev = batch_rev.get(b.id, 0.0)
        cost = batch_cost.get(b.id, 0.0)
        per_batch.append({
            "batch_id": b.id,
            "batch_code": b.batch_code,
            "unit_name": b.unit.name if b.unit else f"Unit {b.unit_id}",
            "revenue_etb": _r(rev),
            "cost_etb": _r(cost),
            "margin_etb": _r(rev - cost),
            "margin_pct": _r(((rev - cost) / rev * 100.0) if rev > 0 else 0.0, 1),
            "quantity_sold_kg": _r(batch_sold.get(b.id, 0.0)),
        })

    # Expenses by category
    by_cat: dict[str, float] = defaultdict(float)
    for e in expenses:
        by_cat[e.category] += e.amount_etb

    # Monthly cashflow series
    monthly: dict[str, dict] = {}
    for s in sales:
        mk = s.sale_date.strftime("%Y-%m")
        monthly.setdefault(mk, {"month": mk, "revenue_etb": 0.0, "expenses_etb": 0.0})
        monthly[mk]["revenue_etb"] += s.revenue_etb
    for e in expenses:
        mk = e.expense_date.strftime("%Y-%m")
        monthly.setdefault(mk, {"month": mk, "revenue_etb": 0.0, "expenses_etb": 0.0})
        monthly[mk]["expenses_etb"] += e.amount_etb
    monthly_series = [
        {"month": k, "revenue_etb": _r(v["revenue_etb"]), "expenses_etb": _r(v["expenses_etb"])}
        for k, v in sorted(monthly.items())
    ]

    # Break-even calculation (where sufficient cost & price data exist)
    var_cost_per_kg = (variable_costs / total_sold) if total_sold > 0 else None
    contribution_margin = (avg_price - var_cost_per_kg) if (var_cost_per_kg is not None and avg_price > 0) else None
    break_even_kg = None
    break_even_note = "Insufficient cost or sales data to compute break-even volume."
    if fixed_costs > 0 and contribution_margin is not None and contribution_margin > 0:
        break_even_kg = round(fixed_costs / contribution_margin, 1)
        break_even_note = (
            f"Fixed costs ({fixed_costs:,.0f} ETB) ÷ contribution margin "
            f"({contribution_margin:,.1f} ETB/kg = {avg_price:,.1f} − {var_cost_per_kg:,.1f} ETB/kg)."
        )
    elif fixed_costs == 0 and total_expenses > 0 and total_sold > 0 and avg_price > 0:
        # All costs recorded as variable — note plainly
        break_even_note = "All recorded expenses are classified as variable; add fixed overhead costs to compute break-even kg."
    elif contribution_margin is not None and contribution_margin <= 0:
        break_even_note = "Variable cost per kg currently meets or exceeds average selling price."

    batches_with_cost = [p for p in per_batch if p["cost_etb"] > 0]
    batches_with_rev = [p for p in per_batch if p["revenue_etb"] > 0]
    avg_cost_per_batch = (sum(p["cost_etb"] for p in batches_with_cost) / len(batches_with_cost)) if batches_with_cost else 0.0
    avg_rev_per_batch = (sum(p["revenue_etb"] for p in batches_with_rev) / len(batches_with_rev)) if batches_with_rev else 0.0

    return {
        "currency": "ETB",
        "total_sales_revenue_etb": _r(total_revenue),
        "total_expenses_etb": _r(total_expenses),
        "variable_expenses_etb": _r(variable_costs),
        "fixed_expenses_etb": _r(fixed_costs),
        "gross_operating_margin_etb": _r(gross_margin_etb),
        "gross_operating_margin_pct": _r(gross_margin_pct, 1),
        "avg_selling_price_etb_per_kg": _r(avg_price),
        "avg_cost_per_batch_etb": _r(avg_cost_per_batch),
        "avg_revenue_per_batch_etb": _r(avg_rev_per_batch),
        "total_harvested_kg": _r(total_harvested),
        "total_sold_kg": _r(total_sold),
        "total_retained_kg": _r(total_retained),
        "total_spoiled_kg": _r(total_spoiled),
        "unsold_production_kg": _r(unsold_kg),
        "break_even_volume_kg": break_even_kg,
        "break_even_note": break_even_note,
        "expenses_by_category": [
            {"category": k, "amount_etb": _r(v)} for k, v in sorted(by_cat.items(), key=lambda kv: -kv[1])
        ],
        "per_batch": per_batch,
        "monthly_series": monthly_series,
    }


def compute_environmental_indicators(
    db: Session,
    unit_id: Optional[int] = None,
    period_start: Optional[date] = None,
    period_end: Optional[date] = None,
) -> dict:
    wc_q = db.query(WasteCollection)
    sms_q = db.query(SpentSubstrate)
    b_q = db.query(ProductionBatch)
    h_q = db.query(HarvestRecord)
    t_q = db.query(Training)
    u_q = db.query(ProductionUnit).filter(ProductionUnit.status == "active")
    bl_q = db.query(WasteBaseline)

    if unit_id is not None:
        wc_q = wc_q.filter(WasteCollection.unit_id == unit_id)
        sms_q = sms_q.filter(SpentSubstrate.unit_id == unit_id)
        b_q = b_q.filter(ProductionBatch.unit_id == unit_id)
        h_q = h_q.filter(HarvestRecord.unit_id == unit_id)
        t_q = t_q.filter(Training.unit_id == unit_id)
        u_q = u_q.filter(ProductionUnit.id == unit_id)
        bl_q = bl_q.filter((WasteBaseline.unit_id == unit_id) | (WasteBaseline.unit_id.is_(None)))

    if period_start:
        wc_q = wc_q.filter(WasteCollection.collection_date >= period_start)
        sms_q = sms_q.filter(SpentSubstrate.collection_date >= period_start)
        h_q = h_q.filter(HarvestRecord.harvest_date >= period_start)
        t_q = t_q.filter(Training.session_date >= period_start)
        b_q = b_q.filter((ProductionBatch.completion_date.is_(None)) | (ProductionBatch.completion_date >= period_start))
    if period_end:
        wc_q = wc_q.filter(WasteCollection.collection_date <= period_end)
        sms_q = sms_q.filter(SpentSubstrate.collection_date <= period_end)
        h_q = h_q.filter(HarvestRecord.harvest_date <= period_end)
        t_q = t_q.filter(Training.session_date <= period_end)
        b_q = b_q.filter((ProductionBatch.inoculation_date.is_(None)) | (ProductionBatch.inoculation_date <= period_end))

    wc_rows = wc_q.all()
    sms_rows = sms_q.all()
    b_rows = b_q.all()
    h_rows = h_q.all()
    t_rows = t_q.all()
    active_units = u_q.all()
    baselines = bl_q.all()

    coffee_waste_utilized = sum(c.quantity_used_kg for c in wc_rows if c.waste_type in COFFEE_TYPES)
    other_residues_utilized = sum(c.quantity_used_kg for c in wc_rows if c.waste_type not in COFFEE_TYPES)
    total_converted = coffee_waste_utilized + other_residues_utilized
    sms_reused = sum(s.quantity_reused_kg for s in sms_rows)
    batches_completed = sum(1 for b in b_rows if b.status == "completed")
    mushrooms_produced = sum(h.fresh_yield_kg for h in h_rows)
    women_trained = sum(t.women_count for t in t_rows)
    youth_trained = sum(t.youth_count for t in t_rows)
    men_trained = sum(t.men_count for t in t_rows)
    supplier_ids = {c.waste_source_id for c in wc_rows if c.waste_source_id is not None}
    total_suppliers = len(supplier_ids) if supplier_ids else len({c.supplier_label for c in wc_rows})

    verified_baseline = next((b for b in baselines if b.verified), None)
    unmanaged_baseline = verified_baseline or (baselines[0] if baselines else None)
    estimated_diverted = total_converted + sms_reused
    if unmanaged_baseline:
        baseline_note = (
            f"Supported by baseline evidence ({unmanaged_baseline.evidence_source}, "
            f"{unmanaged_baseline.unmanaged_waste_kg_per_month:.0f} kg/month unmanaged; "
            f"{'verified' if unmanaged_baseline.verified else 'pending field verification'})."
        )
    else:
        baseline_note = "Baseline survey evidence not yet recorded — figure represents logged waste converted + SMS reused only."

    return {
        "period_start": period_start.isoformat() if period_start else None,
        "period_end": period_end.isoformat() if period_end else None,
        "indicators": [
            {"number": 1, "label": "Coffee-processing waste utilized", "value": _r(coffee_waste_utilized), "unit": "kg"},
            {"number": 2, "label": "Other agricultural residues utilized", "value": _r(other_residues_utilized), "unit": "kg"},
            {"number": 3, "label": "Total organic residues converted into mushroom substrate", "value": _r(total_converted), "unit": "kg"},
            {"number": 4, "label": "Spent mushroom substrate reused", "value": _r(sms_reused), "unit": "kg"},
            {"number": 5, "label": "Community & demo production units operating", "value": len(active_units), "unit": "units"},
            {"number": 6, "label": "Women and youth trained", "value": women_trained + youth_trained, "unit": "participants", "detail": f"Women: {women_trained}, Youth: {youth_trained}, Men: {men_trained}"},
            {"number": 7, "label": "Production batches completed", "value": batches_completed, "unit": "batches"},
            {"number": 8, "label": "Quantity of fresh mushrooms produced", "value": _r(mushrooms_produced), "unit": "kg"},
            {"number": 9, "label": "Participating waste suppliers", "value": total_suppliers, "unit": "suppliers"},
            {"number": 10, "label": "Estimated reduction in unmanaged waste disposal", "value": _r(estimated_diverted), "unit": "kg", "detail": baseline_note, "has_verified_baseline": bool(verified_baseline)},
        ],
        "coffee_waste_utilized_kg": _r(coffee_waste_utilized),
        "other_residues_utilized_kg": _r(other_residues_utilized),
        "total_organic_converted_kg": _r(total_converted),
        "spent_substrate_reused_kg": _r(sms_reused),
        "operating_units": len(active_units),
        "women_trained": women_trained,
        "youth_trained": youth_trained,
        "men_trained": men_trained,
        "women_and_youth_trained": women_trained + youth_trained,
        "batches_completed": batches_completed,
        "mushrooms_produced_kg": _r(mushrooms_produced),
        "participating_suppliers": total_suppliers,
        "estimated_waste_diverted_kg": _r(estimated_diverted),
        "has_verified_baseline": bool(verified_baseline),
        "baseline_note": baseline_note,
    }


def compute_production_reminders(db: Session, unit_id: Optional[int] = None) -> list[dict]:
    bq = db.query(ProductionBatch).filter(ProductionBatch.status == "active")
    if unit_id is not None:
        bq = bq.filter(ProductionBatch.unit_id == unit_id)
    today = date.today()
    reminders = []
    for b in bq.all():
        if b.current_stage == 5 and b.incubation_start_date:
            days = (today - b.incubation_start_date).days
            if days >= 18:
                reminders.append({
                    "batch_id": b.id,
                    "batch_code": b.batch_code,
                    "unit_name": b.unit.name if b.unit else "",
                    "severity": "warning" if days >= 21 else "info",
                    "message": f"Day {days} of incubation — inspect mycelium colonization and prepare to initiate fruiting.",
                })
        elif b.current_stage == 6 and b.fruiting_start_date:
            days = (today - b.fruiting_start_date).days
            if days >= 5:
                reminders.append({
                    "batch_id": b.id,
                    "batch_code": b.batch_code,
                    "unit_name": b.unit.name if b.unit else "",
                    "severity": "info",
                    "message": f"Day {days} of fruiting — check cap expansion and harvest readiness; maintain RH per protocol.",
                })
        elif b.current_stage == 7:
            reminders.append({
                "batch_id": b.id,
                "batch_code": b.batch_code,
                "unit_name": b.unit.name if b.unit else "",
                "severity": "info",
                "message": "Active harvesting stage — record each flush weight and monitor for late-flush contamination.",
            })
        elif b.current_stage == 9:
            has_sms = len(b.spent_records) > 0
            if not has_sms:
                reminders.append({
                    "batch_id": b.id,
                    "batch_code": b.batch_code,
                    "unit_name": b.unit.name if b.unit else "",
                    "severity": "warning",
                    "message": "Batch at spent-substrate stage with no SMS record logged yet — register collection and quality check.",
                })
        elif b.current_stage in (1, 2, 3):
            reminders.append({
                "batch_id": b.id,
                "batch_code": b.batch_code,
                "unit_name": b.unit.name if b.unit else "",
                "severity": "info",
                "message": f"Currently at Stage {b.current_stage} ({STAGE_NAMES.get(b.current_stage)}). Confirm moisture & pasteurization before inoculation.",
            })
    return reminders


def compute_dashboard(db: Session, unit_id: Optional[int] = None) -> dict:
    units_q = db.query(ProductionUnit)
    sensors_q = db.query(Sensor)
    alerts_q = db.query(Alert)
    if unit_id is not None:
        units_q = units_q.filter(ProductionUnit.id == unit_id)
        sensors_q = sensors_q.filter(Sensor.unit_id == unit_id)
        alerts_q = alerts_q.filter(Alert.unit_id == unit_id)

    units = units_q.all()
    sensors = sensors_q.all()
    now = datetime.now(timezone.utc)

    online_count = 0
    latest_temps, latest_hums, latest_co2, latest_sub = [], [], [], []
    sensor_cards = []
    for s in sensors:
        is_online, mins_ago = compute_sensor_online(s, now)
        if is_online:
            online_count += 1
        last_r = (
            db.query(SensorReading)
            .filter(SensorReading.sensor_id == s.id, SensorReading.is_valid.is_(True))
            .order_by(SensorReading.recorded_at.desc())
            .first()
        )
        if last_r:
            if last_r.temperature_c is not None:
                latest_temps.append(last_r.temperature_c)
            if last_r.humidity_pct is not None:
                latest_hums.append(last_r.humidity_pct)
            if last_r.co2_ppm is not None:
                latest_co2.append(last_r.co2_ppm)
            if last_r.substrate_temp_c is not None:
                latest_sub.append(last_r.substrate_temp_c)
        sensor_cards.append({
            "id": s.id,
            "device_uid": s.device_uid,
            "name": s.name,
            "unit_id": s.unit_id,
            "unit_name": s.unit.name if s.unit else "",
            "is_active": s.is_active,
            "is_online": is_online,
            "minutes_since_seen": mins_ago,
            "temperature_c": _r(last_r.temperature_c, 1) if last_r and last_r.temperature_c is not None else None,
            "humidity_pct": _r(last_r.humidity_pct, 1) if last_r and last_r.humidity_pct is not None else None,
            "co2_ppm": _r(last_r.co2_ppm, 0) if last_r and last_r.co2_ppm is not None else None,
            "substrate_temp_c": _r(last_r.substrate_temp_c, 1) if last_r and last_r.substrate_temp_c is not None else None,
            "recorded_at": last_r.recorded_at.isoformat() if last_r else None,
        })

    waste = compute_waste_summary(db, unit_id)
    yield_stats = compute_yield_analytics(db, unit_id)
    sms = compute_sms_summary(db, unit_id)
    finance = compute_finance_summary(db, unit_id)
    env_ind = compute_environmental_indicators(db, unit_id)

    open_alerts = (
        alerts_q.filter(Alert.status == "open")
        .order_by(Alert.created_at.desc())
        .limit(8)
        .all()
    )
    open_alert_count = alerts_q.filter(Alert.status == "open").count()

    # Recent 24h hourly trend averaged across selected unit(s)
    since_24h = now - timedelta(hours=24)
    rq = db.query(SensorReading).filter(
        SensorReading.recorded_at >= since_24h,
        SensorReading.is_valid.is_(True),
    )
    if unit_id is not None:
        rq = rq.filter(SensorReading.unit_id == unit_id)
    recent_readings = rq.order_by(SensorReading.recorded_at.asc()).all()
    buckets: dict[str, dict] = {}
    for r in recent_readings:
        rt = r.recorded_at
        if rt.tzinfo is None:
            rt = rt.replace(tzinfo=timezone.utc)
        bk = rt.strftime("%Y-%m-%d %H:00")
        b = buckets.setdefault(bk, {"time": bk, "temps": [], "hums": [], "co2s": []})
        if r.temperature_c is not None:
            b["temps"].append(r.temperature_c)
        if r.humidity_pct is not None:
            b["hums"].append(r.humidity_pct)
        if r.co2_ppm is not None:
            b["co2s"].append(r.co2_ppm)
    env_trend = []
    for k in sorted(buckets.keys()):
        b = buckets[k]
        env_trend.append({
            "time": k[-5:],
            "timestamp": k,
            "temperature_c": _r(sum(b["temps"]) / len(b["temps"]), 1) if b["temps"] else None,
            "humidity_pct": _r(sum(b["hums"]) / len(b["hums"]), 1) if b["hums"] else None,
            "co2_ppm": _r(sum(b["co2s"]) / len(b["co2s"]), 0) if b["co2s"] else None,
        })

    return {
        "provenance": get_data_provenance(db),
        "scope_unit_id": unit_id,
        "overview": {
            "total_production_units": len(units),
            "active_production_units": sum(1 for u in units if u.status == "active"),
            "active_production_batches": yield_stats["active_batches"],
            "active_sensors": sum(1 for s in sensors if s.is_active),
            "online_sensors": online_count,
            "offline_sensors": sum(1 for s in sensors if s.is_active) - online_count,
            "open_alerts": open_alert_count,
        },
        "environmental": {
            "current_temperature_c": _r(sum(latest_temps) / len(latest_temps), 1) if latest_temps else None,
            "current_humidity_pct": _r(sum(latest_hums) / len(latest_hums), 1) if latest_hums else None,
            "current_co2_ppm": _r(sum(latest_co2) / len(latest_co2), 0) if latest_co2 else None,
            "current_substrate_temp_c": _r(sum(latest_sub) / len(latest_sub), 1) if latest_sub else None,
            "sensor_status": "Online" if online_count > 0 else ("Offline" if sensors else "No Sensors"),
            "sensors": sensor_cards,
            "trend_24h": env_trend,
        },
        "production": {
            "active_batches": yield_stats["active_batches"],
            "completed_batches": yield_stats["completed_batches"],
            "total_substrate_prepared_kg": waste["total_substrate_prepared_kg"],
            "total_mushrooms_harvested_kg": yield_stats["total_fresh_yield_kg"],
            "contamination_rate_pct": yield_stats["contamination_pct"],
            "average_yield_kg": yield_stats["average_yield_per_harvested_batch_kg"],
            "total_production_losses_kg": yield_stats["total_loss_kg"],
            "biological_efficiency_pct": yield_stats["harvested_batches_biological_efficiency_pct"],
        },
        "circular_economy": {
            "coffee_waste_utilized_kg": waste["total_coffee_waste_used_kg"],
            "coffee_waste_received_kg": waste["total_coffee_waste_received_kg"],
            "other_residues_utilized_kg": waste["total_other_residues_used_kg"],
            "spent_substrate_reused_kg": sms["total_reused_kg"],
            "estimated_waste_diverted_kg": env_ind["estimated_waste_diverted_kg"],
            "has_verified_baseline": env_ind["has_verified_baseline"],
        },
        "enterprise": {
            "total_sales_etb": finance["total_sales_revenue_etb"],
            "production_cost_etb": finance["total_expenses_etb"],
            "net_revenue_etb": finance["gross_operating_margin_etb"],
            "operating_margin_pct": finance["gross_operating_margin_pct"],
            "monthly_series": finance["monthly_series"],
        },
        "alerts": [
            {
                "id": a.id,
                "unit_id": a.unit_id,
                "unit_name": a.unit.name if a.unit else "",
                "sensor_name": a.sensor.name if a.sensor else None,
                "alert_type": a.alert_type,
                "severity": a.severity,
                "production_stage": a.production_stage,
                "message": a.message,
                "recommended_action": a.recommended_action,
                "status": a.status,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in open_alerts
        ],
        "yield_by_formulation": yield_stats["by_formulation"],
        "yield_by_unit": yield_stats["by_unit"],
        "waste_by_type": waste["by_waste_type"],
        "reminders": compute_production_reminders(db, unit_id)[:5],
    }

