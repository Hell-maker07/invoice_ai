from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import settings


FOREST_GREEN = colors.HexColor("#14532D")
LIGHT_GREEN_BG = colors.HexColor("#ECFDF5")
AMBER_BG = colors.HexColor("#FFFBEB")
RED_BG = colors.HexColor("#FEF2F2")
SLATE_BORDER = colors.HexColor("#CBD5E1")
SLATE_HEADER = colors.HexColor("#F1F5F9")


def _decision_colors(decision: str):
    if decision == "VERIFIED":
        return colors.HexColor("#15803D"), LIGHT_GREEN_BG
    if decision == "DISCREPANCY DETECTED":
        return colors.HexColor("#B91C1C"), RED_BG
    return colors.HexColor("#B45309"), AMBER_BG


def generate_pdf_report(
    invoice_id: int, payload: Dict[str, Any], report_dir: Path | None = None
) -> str:
    """Generate a professional verification report PDF using ReportLab."""
    report_dir = report_dir if report_dir is not None else settings.report_path
    out_path = report_dir / f"invoice_{invoice_id}_verification_report.pdf"
    out_path.write_bytes(render_pdf_report(invoice_id, payload))
    return str(out_path)


def render_pdf_report(invoice_id: int, payload: Dict[str, Any]) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=FOREST_GREEN,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=FOREST_GREEN,
        spaceBefore=10,
        spaceAfter=5,
    )
    cell_style = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontSize=8.2,
        leading=10.5,
    )

    elements: List[Any] = []
    decision = payload.get("decision", "REVIEW REQUIRED")
    fg_color, bg_color = _decision_colors(decision)

    elements.append(Paragraph("InvoiceGuard AI — Verification Report", title_style))
    elements.append(
        Paragraph(
            f"Generated At: {payload.get('generated_at', '')} | Invoice Record #{invoice_id} | "
            f"Extraction Method: {payload.get('extraction_method', 'N/A')} "
            f"(Confidence: {payload.get('extraction_confidence', 0):.2f})",
            subtitle_style,
        )
    )

    # Decision Banner
    banner = Table(
        [
            [
                Paragraph(f"<b>FINAL DECISION: {decision}</b>", ParagraphStyle("Banner", fontSize=11, textColor=fg_color)),
            ],
            [
                Paragraph(escape(payload.get("summary", "")), cell_style),
            ],
        ],
        colWidths=[7.4 * inch],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg_color),
                ("BOX", (0, 0), (-1, -1), 1.0, fg_color),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(banner)
    elements.append(Spacer(1, 8))

    # Invoice & PO Identification
    inv = payload.get("invoice", {})
    po = payload.get("purchase_order") or {}
    elements.append(Paragraph("1. Invoice & Purchase Order Summary", h2_style))
    meta_rows = [
        [
            Paragraph("<b>Invoice Number</b>", cell_style),
            Paragraph(escape(str(inv.get("invoice_number") or "Missing")), cell_style),
            Paragraph("<b>PO Reference</b>", cell_style),
            Paragraph(escape(str(inv.get("po_number") or "Missing")), cell_style),
        ],
        [
            Paragraph("<b>Vendor Name</b>", cell_style),
            Paragraph(escape(str(inv.get("vendor_name") or "Missing")), cell_style),
            Paragraph("<b>Matched PO</b>", cell_style),
            Paragraph(escape(str(po.get("po_number") or payload.get("po_match_status", "N/A"))), cell_style),
        ],
        [
            Paragraph("<b>Invoice Date</b>", cell_style),
            Paragraph(escape(str(inv.get("invoice_date") or "Missing")), cell_style),
            Paragraph("<b>Currency</b>", cell_style),
            Paragraph(escape(str(inv.get("currency") or "Missing")), cell_style),
        ],
        [
            Paragraph("<b>Vendor Tax ID</b>", cell_style),
            Paragraph(escape(str(inv.get("vendor_tax_id") or "N/A")), cell_style),
            Paragraph("<b>PO Vendor</b>", cell_style),
            Paragraph(escape(str(po.get("vendor_name") or "N/A")), cell_style),
        ],
    ]
    meta_tbl = Table(meta_rows, colWidths=[1.35 * inch, 2.35 * inch, 1.35 * inch, 2.35 * inch])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                ("BACKGROUND", (0, 0), (0, -1), SLATE_HEADER),
                ("BACKGROUND", (2, 0), (2, -1), SLATE_HEADER),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(meta_tbl)

    # Financial Recalculation Comparison
    recalc = payload.get("recalculation") or {}
    elements.append(Paragraph("2. Independent Decimal Financial Recalculation", h2_style))
    fin_rows = [
        [
            Paragraph("<b>Component</b>", cell_style),
            Paragraph("<b>Invoice Extracted</b>", cell_style),
            Paragraph("<b>Independently Recalculated</b>", cell_style),
            Paragraph("<b>Difference</b>", cell_style),
            Paragraph("<b>Status</b>", cell_style),
        ],
        [
            Paragraph("Subtotal", cell_style),
            Paragraph(str(recalc.get("extracted_subtotal") or "N/A"), cell_style),
            Paragraph(str(recalc.get("recalculated_subtotal") or "N/A"), cell_style),
            Paragraph(str(recalc.get("subtotal_difference") or "0.00"), cell_style),
            Paragraph("PASS" if recalc.get("subtotal_within_tolerance") else "CHECK", cell_style),
        ],
        [
            Paragraph("Discount", cell_style),
            Paragraph(str(inv.get("discount") if inv.get("discount") is not None else "0.00"), cell_style),
            Paragraph(str(recalc.get("invoice_discount") or "0.00"), cell_style),
            Paragraph("-", cell_style),
            Paragraph("INFO", cell_style),
        ],
        [
            Paragraph("Tax", cell_style),
            Paragraph(str(recalc.get("extracted_tax") or "N/A"), cell_style),
            Paragraph(str(recalc.get("recalculated_tax") or "N/A"), cell_style),
            Paragraph(str(recalc.get("tax_difference") or "0.00"), cell_style),
            Paragraph("PASS" if recalc.get("tax_within_tolerance") else "CHECK", cell_style),
        ],
        [
            Paragraph("<b>Final Amount</b>", cell_style),
            Paragraph(f"<b>{recalc.get('extracted_final_amount') or 'N/A'}</b>", cell_style),
            Paragraph(f"<b>{recalc.get('recalculated_total') or 'N/A'}</b>", cell_style),
            Paragraph(f"<b>{recalc.get('final_difference') or '0.00'}</b>", cell_style),
            Paragraph("<b>PASS</b>" if recalc.get("final_within_tolerance") else "<b>MISMATCH</b>", cell_style),
        ],
    ]
    fin_tbl = Table(fin_rows, colWidths=[1.4 * inch, 1.5 * inch, 1.8 * inch, 1.4 * inch, 1.3 * inch])
    fin_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                ("BACKGROUND", (0, 0), (-1, 0), FOREST_GREEN),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(fin_tbl)

    # Line Item Comparison
    comparison = payload.get("comparison") or {}
    line_comps = comparison.get("line_comparisons") or []
    if line_comps:
        elements.append(Paragraph("3. Line Item Comparison (Invoice vs PO)", h2_style))
        totals = comparison.get("totals")
        if totals:
            elements.append(
                Paragraph(
                    escape(
                        f"PO payable {totals['currency']} {totals['purchase_order']} | "
                        f"Invoice payable {totals['currency']} {totals['invoice']} | "
                        f"Invoice minus PO {totals['currency']} {totals['difference']}"
                    ),
                    cell_style,
                )
            )
            elements.append(Spacer(1, 4))
        lc_rows = [[
            Paragraph("<b>SKU / Description</b>", cell_style),
            Paragraph("<b>PO Qty</b>", cell_style),
            Paragraph("<b>Inv Qty</b>", cell_style),
            Paragraph("<b>PO Price</b>", cell_style),
            Paragraph("<b>Inv Price</b>", cell_style),
            Paragraph("<b>Status</b>", cell_style),
        ]]
        for lc in line_comps:
            lc_rows.append([
                Paragraph(escape(f"{lc.get('sku') or ''} {lc.get('description', '')}"), cell_style),
                Paragraph(str(lc.get("po_qty") or "-"), cell_style),
                Paragraph(str(lc.get("inv_qty") or "-"), cell_style),
                Paragraph(str(lc.get("po_unit_price") or "-"), cell_style),
                Paragraph(str(lc.get("inv_unit_price") or "-"), cell_style),
                Paragraph(str(lc.get("status", "")), cell_style),
            ])
        lc_tbl = Table(lc_rows, colWidths=[2.7 * inch, 0.8 * inch, 0.8 * inch, 0.95 * inch, 0.95 * inch, 1.2 * inch])
        lc_tbl.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                    ("BACKGROUND", (0, 0), (-1, 0), SLATE_HEADER),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(lc_tbl)

    # Discrepancies
    discs = payload.get("discrepancies") or []
    elements.append(Paragraph("4. Detected Discrepancies & Evidence", h2_style))
    if not discs:
        evidence_summary = (
            "All checks passed within configured tolerances."
            if decision == "VERIFIED"
            else "The available evidence did not establish a confirmed discrepancy. See the decision summary for the review reason."
        )
        elements.append(Paragraph(evidence_summary, cell_style))
    else:
        d_rows = [[
            Paragraph("<b>Type</b>", cell_style),
            Paragraph("<b>Severity</b>", cell_style),
            Paragraph("<b>Expected vs Actual</b>", cell_style),
            Paragraph("<b>Explanation & Evidence</b>", cell_style),
        ]]
        for d in discs:
            d_rows.append([
                Paragraph(str(d.get("discrepancy_type", "")), cell_style),
                Paragraph(str(d.get("severity", "")), cell_style),
                Paragraph(f"Exp: {escape(str(d.get('expected_value')))}<br/>Act: {escape(str(d.get('actual_value')))}", cell_style),
                Paragraph(f"{escape(str(d.get('explanation')))}<br/><i>Evidence: {escape(str(d.get('evidence')))}</i>", cell_style),
            ])
        d_tbl = Table(d_rows, colWidths=[1.4 * inch, 0.8 * inch, 1.7 * inch, 3.5 * inch])
        d_tbl.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                    ("BACKGROUND", (0, 0), (-1, 0), RED_BG),
                    ("PADDING", (0, 0), (-1, -1), 4),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(d_tbl)

    # Agent Execution Trace Summary
    trace = payload.get("execution_trace") or []
    if trace:
        elements.append(Paragraph("5. Autonomous Agent Execution Trace", h2_style))
        t_rows = [[
            Paragraph("<b>#</b>", cell_style),
            Paragraph("<b>Stage / Tool</b>", cell_style),
            Paragraph("<b>Status</b>", cell_style),
            Paragraph("<b>Observation & Next Action</b>", cell_style),
        ]]
        for step in trace:
            t_rows.append([
                Paragraph(str(step.get("step_number", "")), cell_style),
                Paragraph(f"{step.get('stage_name')}<br/><i>{step.get('tool_called')}()</i>", cell_style),
                Paragraph(str(step.get("status", "")), cell_style),
                Paragraph(f"{escape(str(step.get('output_summary')))}<br/>Next: {escape(str(step.get('reason_for_next_action')))}", cell_style),
            ])
        t_tbl = Table(t_rows, colWidths=[0.35 * inch, 1.75 * inch, 0.9 * inch, 4.4 * inch])
        t_tbl.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                    ("BACKGROUND", (0, 0), (-1, 0), SLATE_HEADER),
                    ("PADDING", (0, 0), (-1, -1), 4),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(t_tbl)

    # Human Review Status
    reviews = payload.get("human_reviews") or []
    if reviews:
        elements.append(Paragraph("6. Human Review & Audit Record", h2_style))
        for rev in reviews:
            elements.append(
                Paragraph(
                    f"Status: <b>{escape(rev.get('status', 'Pending'))}</b> | "
                    f"Escalation: {escape(rev.get('escalation_reason') or 'N/A')}<br/>"
                    f"Reviewer: {escape(rev.get('reviewer_name') or 'Pending')} | "
                    f"Decision: {escape(rev.get('reviewer_decision') or 'Pending')}<br/>"
                    f"Reason: {escape(rev.get('decision_reason') or 'Pending')}<br/>"
                    f"Reviewed at: {escape(rev.get('reviewed_at') or 'Pending')}<br/>"
                    f"Notes: {escape(rev.get('reviewer_notes') or 'N/A')}",
                    cell_style,
                )
            )

    doc.build(elements)
    return buffer.getvalue()
