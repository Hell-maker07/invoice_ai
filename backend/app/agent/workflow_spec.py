import json
from pathlib import Path
from typing import Any, Dict

from app.config import PROJECT_ROOT


WORKFLOW_SPEC: Dict[str, Any] = {
    "name": "InvoiceGuard AI Autonomous Verification Agent",
    "version": "1.0.0",
    "architecture": "Explicit Auditable State Machine with Whitelisted Verification Tools",
    "entry_stage": "UPLOAD_INVOICE",
    "stages": [
        {
            "id": "UPLOAD_INVOICE",
            "order": 1,
            "label": "Upload invoice",
            "description": "Receive uploaded PDF/image document, compute SHA-256 hash, validate file presence.",
            "tool": None,
            "next_stage": "EXTRACT_STRUCTURED_FIELDS",
        },
        {
            "id": "EXTRACT_STRUCTURED_FIELDS",
            "order": 2,
            "label": "Extract structured fields",
            "description": "Extract text/OCR via PyMuPDF + Tesseract, sanitize prompt injections, extract schema via Gemini API or labelled local fallback.",
            "tool": "extract_invoice",
            "transitions": [
                {
                    "condition": "DocumentReadError (corrupt, empty, unsupported, unreadable)",
                    "action": "Abort normal verification and escalate cleanly",
                    "next_stage": "GENERATE_REPORT_AND_ESCALATE",
                },
                {
                    "condition": "overall_confidence < MIN_EXTRACTION_CONFIDENCE and retries < MAX_EXTRACTION_RETRIES",
                    "action": "Retry extract_invoice(is_retry=True) with alternative OCR PSM mode",
                    "next_stage": "EXTRACT_STRUCTURED_FIELDS",
                },
                {
                    "condition": "Extraction complete",
                    "next_stage": "VALIDATE_INFORMATION",
                },
            ],
        },
        {
            "id": "VALIDATE_INFORMATION",
            "order": 3,
            "label": "Validate information",
            "description": "Run missing-field, low-confidence, duplicate-invoice, invalid-data, and prompt-injection guardrails.",
            "tool": "validate_invoice",
            "next_stage": "RETRIEVE_MATCHING_PO",
        },
        {
            "id": "RETRIEVE_MATCHING_PO",
            "order": 4,
            "label": "Retrieve matching PO",
            "description": "Look up matching Purchase Order by exact PO number; adapt with safe vendor+SKU lookup if missing.",
            "tool": "retrieve_purchase_order",
            "transitions": [
                {
                    "condition": "po_match.status in ('NO_MATCH', 'MISSING_PO_REF')",
                    "action": "Invoke retrieve_purchase_order(allow_alternative_lookup=True); escalate if ambiguous or unmatched",
                    "next_stage": "COMPARE_INVOICE_AND_PO",
                },
                {
                    "condition": "Unique PO matched",
                    "next_stage": "COMPARE_INVOICE_AND_PO",
                },
            ],
        },
        {
            "id": "COMPARE_INVOICE_AND_PO",
            "order": 5,
            "label": "Compare invoice and PO",
            "description": "Compare vendor, currency, discount, and line-item quantities/unit prices/SKUs against PO.",
            "tool": "compare_invoice_with_po",
            "next_stage": "RECALCULATE_FINANCIAL_VALUES",
        },
        {
            "id": "RECALCULATE_FINANCIAL_VALUES",
            "order": 6,
            "label": "Recalculate financial values",
            "description": "Independently recalculate line totals, subtotals, discounts, taxes, and payable total using Python Decimal.",
            "tool": "recalculate_invoice",
            "next_stage": "COMBINE_RESULTS_AND_DECIDE",
        },
        {
            "id": "COMBINE_RESULTS_AND_DECIDE",
            "order": 7,
            "label": "Combine results into a decision",
            "description": "Classify discrepancies, assign severity, attach evidence, and produce VERIFIED / REVIEW REQUIRED / DISCREPANCY DETECTED.",
            "tool": "classify_discrepancies",
            "next_stage": "GENERATE_REPORT_AND_ESCALATE",
        },
        {
            "id": "GENERATE_REPORT_AND_ESCALATE",
            "order": 8,
            "label": "Generate report and escalate if needed",
            "description": "Generate PDF & JSON verification reports and create HumanReviewRecord when escalation is required.",
            "tools": ["generate_verification_report", "request_human_review"],
            "terminal": True,
        },
    ],
    "allowed_tools": [
        "extract_invoice",
        "validate_invoice",
        "retrieve_purchase_order",
        "compare_invoice_with_po",
        "recalculate_invoice",
        "classify_discrepancies",
        "generate_verification_report",
        "request_human_review",
    ],
    "escalation_conditions": [
        "DocumentReadError (corrupt, empty, unsupported, or illegible file)",
        "overall_confidence < MIN_EXTRACTION_CONFIDENCE after allowed retry",
        "Missing mandatory fields (invoice_number, invoice_date, vendor_name, po_number, currency, final_amount, line_items)",
        "Purchase order unmatched (NO_MATCH) or ambiguous (AMBIGUOUS) or missing reference",
        "Duplicate invoice detected (same vendor + invoice_number)",
        "Invalid data detected (negative/zero quantity, negative unit price, malformed date, unsupported currency)",
        "Any reliable financial, quantity, unit price, vendor, or line-item discrepancy detected",
    ],
    "outcomes": ["VERIFIED", "REVIEW REQUIRED", "DISCREPANCY DETECTED"],
}


def export_workflow_json(output_path: Path | None = None) -> Path:
    target = output_path or (PROJECT_ROOT / "exports" / "invoiceguard_workflow.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(WORKFLOW_SPEC, indent=2), encoding="utf-8")
    return target
