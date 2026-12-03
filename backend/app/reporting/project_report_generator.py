import json
from pathlib import Path
from typing import Any, Dict, List

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.config import PROJECT_ROOT

RESULTS_JSON = PROJECT_ROOT / "backend" / "evaluation" / "results.json"
OUT_PDF = PROJECT_ROOT / "docs" / "InvoiceGuard_AI_Project_Report.pdf"
GITHUB_REPO_URL = "https://github.com/Hell-maker07/invoice_ai"

FOREST = colors.HexColor("#14532D")
LIGHT_GREEN = colors.HexColor("#ECFDF5")
SLATE_BG = colors.HexColor("#F8FAFC")
SLATE_BORDER = colors.HexColor("#CBD5E1")
DARK_TEXT = colors.HexColor("#0F172A")


def _build_architecture_diagram() -> Drawing:
    """Clean vector architecture diagram matching the implemented InvoiceGuard AI system."""
    d = Drawing(510, 175)

    def box(x, y, w, h, title, subtitle, fill=SLATE_BG, stroke=FOREST):
        d.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=fill, strokeColor=stroke, strokeWidth=1.0))
        d.add(String(x + w / 2, y + h - 14, title, textAnchor="middle", fontName="Helvetica-Bold", fontSize=7.8, fillColor=FOREST))
        d.add(String(x + w / 2, y + h - 25, subtitle, textAnchor="middle", fontName="Helvetica", fontSize=6.4, fillColor=DARK_TEXT))

    def arrow(x1, y1, x2, y2):
        d.add(Line(x1, y1, x2, y2, strokeColor=colors.HexColor("#475569"), strokeWidth=1.0))
        if abs(x2 - x1) >= abs(y2 - y1):
            dx = -4 if x2 > x1 else 4
            d.add(Polygon([x2, y2, x2 + dx, y2 + 2.5, x2 + dx, y2 - 2.5], fillColor=colors.HexColor("#475569")))
        else:
            dy = -4 if y2 > y1 else 4
            d.add(Polygon([x2, y2, x2 - 2.5, y2 + dy, x2 + 2.5, y2 + dy], fillColor=colors.HexColor("#475569")))

    # Top row: Frontend -> FastAPI -> Agent State Machine
    box(5, 125, 145, 42, "React + TS Frontend", "Dashboard, Upload, Trace, Review", fill=LIGHT_GREEN)
    box(180, 125, 140, 42, "FastAPI Backend API", "Validation, Routes, Background Tasks")
    box(350, 125, 155, 42, "Autonomous Agent Core", "8-Stage State Machine + Trace", fill=LIGHT_GREEN)
    arrow(150, 146, 180, 146)
    arrow(320, 146, 350, 146)

    # Middle row: Extraction, Deterministic Verification, Tools
    box(5, 62, 155, 44, "Document & AI Extraction", "PyMuPDF, Tesseract OCR, Gemini/Fallback")
    box(180, 62, 155, 44, "Deterministic Verification", "Decimal Calc, PO Match, Guardrails")
    box(355, 62, 150, 44, "Whitelisted Tool Registry", "8 Predefined Tools (No Code Exec)")
    arrow(427, 125, 427, 106)
    arrow(355, 84, 335, 84)
    arrow(180, 84, 160, 84)

    # Bottom row: Data, Reporting, Evaluation
    box(5, 5, 155, 40, "Persistent SQLite / Postgres", "POs, Invoices, Traces, Audit Logs")
    box(180, 5, 155, 40, "ReportLab PDF & JSON", "Evidence-Backed AP Reports")
    box(355, 5, 150, 40, "24-Case Eval Framework", "Accuracy, F1, Latency, Time Saved")
    arrow(250, 62, 250, 45)
    arrow(82, 62, 82, 45)
    arrow(430, 62, 430, 45)

    return d


def generate_project_report() -> Path:
    eval_data: Dict[str, Any] = {}
    if RESULTS_JSON.exists():
        eval_data = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))

    acc = eval_data.get("accuracy_metrics", {})
    wf = eval_data.get("workflow_metrics", {})
    op = eval_data.get("operational_metrics", {})
    per_case: List[Dict[str, Any]] = eval_data.get("per_case_results", [])

    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=LETTER,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
    )

    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("T", parent=styles["Heading1"], fontSize=17, textColor=FOREST, spaceAfter=2)
    sub_s = ParagraphStyle("S", parent=styles["Normal"], fontSize=8.8, textColor=colors.HexColor("#475569"), spaceAfter=8)
    h2_s = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11.5, textColor=FOREST, spaceBefore=7, spaceAfter=3)
    body_s = ParagraphStyle("B", parent=styles["Normal"], fontSize=8.7, leading=11.5, textColor=DARK_TEXT, spaceAfter=4)
    cell_s = ParagraphStyle("C", parent=styles["Normal"], fontSize=7.6, leading=9.5, textColor=DARK_TEXT)

    story: List[Any] = []

    # PAGE 1: Problem Statement, Architecture Diagram, Guardrails
    story.append(Paragraph("InvoiceGuard AI — Autonomous Invoice Verification Agent", title_s))
    story.append(
        Paragraph(
            "College AI Project Report | Autonomous Accounts Payable Verification & Discrepancy Detection",
            sub_s,
        )
    )

    story.append(
        Paragraph(
            f'GitHub repository <link href="{GITHUB_REPO_URL}" color="#146047"><u>{GITHUB_REPO_URL}</u></link>',
            sub_s,
        )
    )

    story.append(Paragraph("1. Problem Statement", h2_s))
    story.append(
        Paragraph(
            "Businesses process high volumes of vendor invoices that must be manually verified against Purchase Orders (POs) across vendor identity, PO references, line-item SKUs, quantities, unit prices, discounts, taxes (including GST components), subtotals, and final payable totals. Manual verification is slow, repetitive, and prone to human oversight, creating financial leakage from overbilling or duplicate submissions. <b>InvoiceGuard AI</b> addresses this operational challenge through an autonomous verification agent that answers one decisive question: <i>Can this invoice be safely approved?</i> Every invoice yields an evidence-backed recommendation—<b>VERIFIED</b>, <b>REVIEW REQUIRED</b>, or <b>DISCREPANCY DETECTED</b>—without ever autonomously initiating payments.",
            body_s,
        )
    )

    story.append(Paragraph("2. System Architecture Diagram", h2_s))
    story.append(
        Paragraph(
            "InvoiceGuard AI separates the React/TypeScript operational UI, FastAPI backend, explicit 8-stage autonomous agent orchestrator, document extraction (PyMuPDF, Tesseract OCR, Google Gemini API with strict Pydantic validation and clearly labelled local fallback), deterministic Python Decimal verification engine, SQLAlchemy persistence (SQLite/PostgreSQL), and ReportLab/JSON reporting.",
            body_s,
        )
    )
    story.append(_build_architecture_diagram())
    story.append(Spacer(1, 4))

    story.append(Paragraph("3. Guardrails and Safety Architecture", h2_s))
    guardrail_rows = [
        [Paragraph("<b>Guardrail</b>", cell_s), Paragraph("<b>Implemented Control</b>", cell_s)],
        [Paragraph("Missing Field & Low Confidence", cell_s), Paragraph("Low extraction confidence triggers one retry by default. Missing mandatory fields and persistent low confidence require human review.", cell_s)],
        [Paragraph("Arithmetic & PO Matching", cell_s), Paragraph("All line totals, discounts, taxes, and totals recalculated via Python Decimal. Ambiguous PO matches never guess—they escalate to human review.", cell_s)],
        [Paragraph("Duplicate & Invalid Data", cell_s), Paragraph("Detects duplicate (vendor, invoice_number) pairs, non-positive quantities, negative prices, malformed dates, and unsupported currencies.", cell_s)],
        [Paragraph("LLM, Prompt Injection & Tool Safety", cell_s), Paragraph("Detected document directives are removed from the extraction prompt and the invoice goes to review. Pydantic validates structured output.", cell_s)],
        [Paragraph("Human-in-the-Loop & Audit", cell_s), Paragraph("Escalated cases require a mandatory reviewer decision reason; audit records preserve the original agent decision alongside manual resolutions.", cell_s)],
    ]
    g_tbl = Table(guardrail_rows, colWidths=[1.8 * inch, 5.6 * inch])
    g_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, SLATE_BORDER),
                ("BACKGROUND", (0, 0), (-1, 0), FOREST),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("PADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(g_tbl)

    # PAGE 2: Evaluation Metrics & Evaluation Results
    story.append(PageBreak())
    story.append(Paragraph("4. Evaluation Metrics & Methodology", h2_s))
    story.append(
        Paragraph(
            "Metrics are computed reproducibly via <i>backend/evaluation/run_evaluation.py</i> against a 24-case labelled synthetic dataset in an isolated SQLite database. Precision, Recall, F1, and False-Positive Rate evaluate discrepancy detection (positive class: DISCREPANCY DETECTED); Classification Accuracy measures exact 3-class outcome agreement (VERIFIED, REVIEW REQUIRED, DISCREPANCY DETECTED).",
            body_s,
        )
    )

    story.append(Paragraph("5. Measured Evaluation Results", h2_s))
    metric_rows = [
        [Paragraph("<b>Metric Category</b>", cell_s), Paragraph("<b>Metric Name</b>", cell_s), Paragraph("<b>Measured Value</b>", cell_s), Paragraph("<b>Definition / Notes</b>", cell_s)],
        [Paragraph("Accuracy", cell_s), Paragraph("Field Extraction Accuracy", cell_s), Paragraph(f"{acc.get('field_extraction_accuracy', 0)*100:.2f}%", cell_s), Paragraph("Exact header & financial field match on readable invoices", cell_s)],
        [Paragraph("Accuracy", cell_s), Paragraph("Classification Accuracy", cell_s), Paragraph(f"{acc.get('classification_accuracy', 0)*100:.2f}%", cell_s), Paragraph(f"{sum(case['decision_match'] for case in per_case)}/{len(per_case)} cases matched the expected outcome", cell_s)],
        [Paragraph("Accuracy", cell_s), Paragraph("Discrepancy Precision / Recall / F1", cell_s), Paragraph(f"{acc.get('precision', 0)*100:.1f}% / {acc.get('recall', 0)*100:.1f}% / {acc.get('f1_score', 0)*100:.1f}%", cell_s), Paragraph("Binary discrepancy detection performance", cell_s)],
        [Paragraph("Accuracy", cell_s), Paragraph("False-Positive Rate", cell_s), Paragraph(f"{acc.get('false_positive_rate', 0)*100:.2f}%", cell_s), Paragraph("Non-discrepant invoices falsely flagged as discrepancies", cell_s)],
        [Paragraph("Workflow", cell_s), Paragraph("Auto-Verification Rate", cell_s), Paragraph(f"{wf.get('successful_automated_verification_rate', 0)*100:.2f}%", cell_s), Paragraph("3/24 clean/rounding cases resolved without human review (21/24 are adversarial)", cell_s)],
        [Paragraph("Workflow", cell_s), Paragraph("Avg Processing Time", cell_s), Paragraph(f"{wf.get('avg_processing_time_ms', 0):.2f} ms", cell_s), Paragraph("End-to-end 8-stage agent run including PDF report generation", cell_s)],
        [Paragraph("Workflow", cell_s), Paragraph("Failed Processing Rate", cell_s), Paragraph(f"{wf.get('failed_processing_rate', 0)*100:.2f}%", cell_s), Paragraph("1/24 intentionally corrupt PDF safely escalated without crash", cell_s)],
        [Paragraph("Operational", cell_s), Paragraph("Modelled Time Saved", cell_s), Paragraph(f"{op.get('estimated_time_saved_minutes', 0)} min / 24 inv", cell_s), Paragraph(f"Uses an assumed manual baseline of {op.get('manual_baseline_minutes_per_invoice', 8.5)} min per invoice", cell_s)],
    ]
    m_tbl = Table(metric_rows, colWidths=[0.9 * inch, 1.85 * inch, 1.45 * inch, 3.2 * inch])
    m_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, SLATE_BORDER),
                ("BACKGROUND", (0, 0), (-1, 0), FOREST),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("PADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(m_tbl)
    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            f"<b>Environment & Limitations:</b> {eval_data.get('environment_notes', 'Evaluated locally on macOS.')}",
            body_s,
        )
    )

    story.append(Paragraph("6. Team Contributions (Editable Allocation)", h2_s))
    team_rows = [
        [Paragraph("<b>Team Member</b>", cell_s), Paragraph("<b>Primary Area</b>", cell_s), Paragraph("<b>Completed & Owned Responsibilities</b>", cell_s)],
        [
            Paragraph("SAUBHAGYA", cell_s),
            Paragraph("Agent & Backend", cell_s),
            Paragraph("Autonomous 8-stage agent orchestrator, whitelisted tool registry, PO matching & ambiguity handling, comparison engine, Decimal recalculation, discrepancy classification, retry/recovery, human escalation & audit state management.", cell_s),
        ],
        [
            Paragraph("SAKSHI", cell_s),
            Paragraph("Document Processing & Frontend", cell_s),
            Paragraph("PyMuPDF + Tesseract OCR pipeline, Pydantic extraction schema & validation, upload workflow, enterprise React/TypeScript dashboard, discrepancy & PO views, ReportLab PDF/JSON reports, 24-case test dataset, evaluation & documentation.", cell_s),
        ],
    ]
    t_tbl = Table(team_rows, colWidths=[1.1 * inch, 1.45 * inch, 4.85 * inch])
    t_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, SLATE_BORDER),
                ("BACKGROUND", (0, 0), (-1, 0), SLATE_BG),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(t_tbl)

    # PAGE 3: Test Set Coverage (All 24 Scenarios)
    story.append(PageBreak())
    story.append(Paragraph("7. Test Set Coverage (24 Labelled Scenarios)", h2_s))
    story.append(
        Paragraph(
            "Every scenario in the evaluation suite was executed end-to-end through the autonomous agent state machine, producing the measured results summarized below.",
            body_s,
        )
    )

    cov_rows = [[
        Paragraph("<b>ID</b>", cell_s),
        Paragraph("<b>Scenario</b>", cell_s),
        Paragraph("<b>Expected</b>", cell_s),
        Paragraph("<b>Actual</b>", cell_s),
        Paragraph("<b>Latency</b>", cell_s),
        Paragraph("<b>Match</b>", cell_s),
    ]]
    for c in per_case:
        cov_rows.append([
            Paragraph(str(c.get("case_id", "")), cell_s),
            Paragraph(str(c.get("scenario", "")), cell_s),
            Paragraph(str(c.get("expected_decision", "")), cell_s),
            Paragraph(str(c.get("actual_decision", "")), cell_s),
            Paragraph(f"{c.get('processing_time_ms', 0)} ms", cell_s),
            Paragraph("PASS" if c.get("decision_match") else "FAIL", cell_s),
        ])

    cov_tbl = Table(cov_rows, colWidths=[0.65 * inch, 2.55 * inch, 1.45 * inch, 1.45 * inch, 0.7 * inch, 0.6 * inch])
    cov_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.35, SLATE_BORDER),
                ("BACKGROUND", (0, 0), (-1, 0), FOREST),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("PADDING", (0, 0), (-1, -1), 3),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(cov_tbl)

    doc.build(story)
    return OUT_PDF


if __name__ == "__main__":
    p = generate_project_report()
    print("Generated project report PDF at:", p)
