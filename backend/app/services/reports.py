import csv
import io
from datetime import datetime, timezone
from typing import Iterable, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


FOREST = colors.HexColor("#1F4E3D")
FOREST_LIGHT = colors.HexColor("#EAF2EE")
COFFEE = colors.HexColor("#8B5A2B")
STONE = colors.HexColor("#E5E2D9")
INK = colors.HexColor("#1C2421")
MUTED = colors.HexColor("#5C6661")


def build_csv_bytes(headers: Sequence[str], rows: Iterable[Sequence]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    return buf.getvalue().encode("utf-8-sig")


def build_project_report_pdf(report_title: str, report_code: str, period_label: str, scope_label: str, summary: dict) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=report_title,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleBrand", parent=styles["Title"], textColor=FOREST, fontSize=18, leading=22, alignment=0, spaceAfter=4)
    sub_style = ParagraphStyle("SubBrand", parent=styles["Normal"], textColor=COFFEE, fontSize=9.5, leading=13, spaceAfter=12)
    h2_style = ParagraphStyle("H2", parent=styles["Heading2"], textColor=FOREST, fontSize=12.5, leading=16, spaceBefore=12, spaceAfter=6)
    body_style = ParagraphStyle("Body", parent=styles["Normal"], textColor=INK, fontSize=9, leading=12.5)
    note_style = ParagraphStyle("Note", parent=styles["Normal"], textColor=MUTED, fontSize=7.8, leading=10.5)

    story = []
    story.append(Paragraph("SmartMushroom-Ethiopia (SCBM-PMS)", sub_style))
    story.append(Paragraph(report_title, title_style))
    story.append(Paragraph(
        f"Report Code: <b>{report_code}</b> &nbsp;|&nbsp; Period: <b>{period_label}</b> &nbsp;|&nbsp; "
        f"Scope: <b>{scope_label}</b><br/>"
        f"ECUSTA-HLI · Hawassa Zuria & Hawassa City, Sidama, Ethiopia · GEF SGP OP8 Proposal Prototype",
        note_style,
    ))
    story.append(Spacer(1, 10))

    provenance = summary.get("provenance", {})
    if provenance.get("is_illustrative_seed"):
        banner = Table(
            [[Paragraph(
                "<b>DEMONSTRATION NOTICE:</b> This report was generated from illustrative seed records loaded for the "
                "GEF SGP OP8 prototype proposal demonstration. Replace with verified field and IoT records prior to institutional reporting.",
                ParagraphStyle("Warn", parent=body_style, textColor=COFFEE, fontSize=8.3),
            )]],
            colWidths=[doc.width],
        )
        banner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FDF6EE")),
            ("BOX", (0, 0), (-1, -1), 0.75, COFFEE),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(banner)
        story.append(Spacer(1, 10))

    # Section 1: 10 Environmental Indicators
    env = summary.get("environmental", {})
    indicators = env.get("indicators", [])
    if indicators:
        story.append(Paragraph("1. Project Environmental & Circular Economy Indicators", h2_style))
        data = [["#", "Indicator", "Value", "Unit"]]
        for ind in indicators:
            data.append([str(ind["number"]), ind["label"], f"{ind['value']}", ind["unit"]])
        tbl = Table(data, colWidths=[1.0 * cm, 11.4 * cm, 2.8 * cm, 2.2 * cm])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), FOREST),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ALIGN", (2, 0), (2, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FOREST_LIGHT]),
            ("GRID", (0, 0), (-1, -1), 0.4, STONE),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(tbl)
        if env.get("baseline_note"):
            story.append(Spacer(1, 4))
            story.append(Paragraph(f"<i>Indicator 10 note:</i> {env['baseline_note']}", note_style))

    # Section 2: Production & Yield Performance
    prod = summary.get("production", {})
    if prod:
        story.append(Paragraph("2. Mushroom Production & Biological Efficiency", h2_style))
        pdata = [
            ["Metric", "Value", "Metric", "Value"],
            ["Total fresh yield", f"{prod.get('total_fresh_yield_kg', 0)} kg", "Harvested BE (%)", f"{prod.get('harvested_batches_biological_efficiency_pct', 0)}%"],
            ["Dry substrate prepared", f"{prod.get('total_substrate_dry_kg', 0)} kg", "Yield / kg dry substrate", f"{prod.get('yield_per_kg_dry_substrate', 0)} kg"],
            ["Contamination rate", f"{prod.get('contamination_pct', 0)}%", "Production loss", f"{prod.get('total_loss_kg', 0)} kg ({prod.get('production_loss_pct', 0)}%)"],
            ["Active / completed batches", f"{prod.get('active_batches', 0)} / {prod.get('completed_batches', 0)}", "Avg cycle duration", f"{prod.get('average_cycle_duration_days') or '—'} days"],
        ]
        ptbl = Table(pdata, colWidths=[4.8 * cm, 3.9 * cm, 4.8 * cm, 3.9 * cm])
        ptbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COFFEE),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAF7F3")]),
            ("GRID", (0, 0), (-1, -1), 0.4, STONE),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(ptbl)

    # Section 3: Financial & Enterprise Summary
    fin = summary.get("finance", {})
    if fin:
        story.append(Paragraph("3. Community Enterprise & Market Performance (ETB)", h2_style))
        fdata = [
            ["Metric", "Value", "Metric", "Value"],
            ["Total sales revenue", f"ETB {fin.get('total_sales_revenue_etb', 0):,.2f}", "Total expenses", f"ETB {fin.get('total_expenses_etb', 0):,.2f}"],
            ["Gross operating margin", f"ETB {fin.get('gross_operating_margin_etb', 0):,.2f}", "Operating margin (%)", f"{fin.get('gross_operating_margin_pct', 0)}%"],
            ["Average selling price", f"ETB {fin.get('avg_selling_price_etb_per_kg', 0):,.2f}/kg", "Break-even volume", f"{fin.get('break_even_volume_kg') or 'N/A'} kg"],
            ["Quantity sold", f"{fin.get('total_sold_kg', 0)} kg", "Unsold production", f"{fin.get('unsold_production_kg', 0)} kg"],
        ]
        ftbl = Table(fdata, colWidths=[4.8 * cm, 3.9 * cm, 4.8 * cm, 3.9 * cm])
        ftbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), FOREST),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FOREST_LIGHT]),
            ("GRID", (0, 0), (-1, -1), 0.4, STONE),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(ftbl)

    # Section 4: Spent Substrate Safety Statement
    story.append(Paragraph("4. Spent Mushroom Substrate Quality & Governance Note", h2_style))
    story.append(Paragraph(
        "Spent mushroom substrate is not automatically classified as safe fertilizer. Every lot requires documented quality "
        "and maturity verification (pH, moisture, visual mold check) before agricultural application. "
        "Institutional data ownership and backups are maintained by ECUSTA-HLI, with community production groups retaining "
        "scoped access to their own unit records.",
        body_style,
    ))

    story.append(Spacer(1, 14))
    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story.append(Paragraph(f"Generated by SmartMushroom-Ethiopia API on {gen_ts}.", note_style))

    doc.build(story)
    return buffer.getvalue()

