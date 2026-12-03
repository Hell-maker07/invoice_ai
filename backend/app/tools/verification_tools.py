from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.extraction.extractor_service import extract_invoice_from_file
from app.models.models import (
    HumanReviewRecord,
    Invoice,
    PurchaseOrder,
)
from app.reporting.json_report import generate_json_report
from app.reporting.pdf_report import generate_pdf_report
from app.schemas.extraction import ExtractedInvoiceSchema
from app.tools.registry import ToolRegistry
from app.verification.arithmetic import recalculate_invoice_financials
from app.verification.decision_engine import (
    classify_and_collect_discrepancies,
    decide_verification_outcome,
)
from app.verification.comparator import compare_invoice_and_po
from app.verification.guardrails import ValidationReport, validate_invoice_data
from app.verification.matcher import POMatchResult, lookup_purchase_order


def extract_invoice(file_path: str, is_retry: bool = False):
    """Tool 1: Extract structured invoice metadata, line items, confidence & provenance."""
    return extract_invoice_from_file(file_path=file_path, is_retry=is_retry)


def validate_invoice(
    db: Session,
    invoice_id: int,
    extracted: ExtractedInvoiceSchema,
) -> ValidationReport:
    """Tool 2: Check mandatory fields, numeric values, date formats, duplicates & confidence."""
    return validate_invoice_data(db=db, current_invoice_id=invoice_id, extracted=extracted)


def retrieve_purchase_order(
    db: Session,
    extracted: ExtractedInvoiceSchema,
    allow_alternative_lookup: bool = False,
) -> POMatchResult:
    """Tool 3: Search PO database, validate vendor & PO identity, detect ambiguity."""
    return lookup_purchase_order(
        db=db,
        extracted=extracted,
        allow_alternative_lookup=allow_alternative_lookup,
    )


def compare_invoice_with_po(
    extracted: ExtractedInvoiceSchema,
    po: PurchaseOrder,
) -> Dict[str, Any]:
    """Tool 4: Compare vendor, currency, discount, and line items between invoice and PO."""
    return compare_invoice_and_po(extracted=extracted, po=po)


def recalculate_invoice(
    extracted: ExtractedInvoiceSchema,
    matched_po: Optional[PurchaseOrder] = None,
) -> Dict[str, Any]:
    """Tool 5: Independently recalculate line totals, subtotals, discounts, taxes, and total using Decimal."""
    return recalculate_invoice_financials(extracted=extracted, matched_po=matched_po)


def classify_discrepancies(
    validation: ValidationReport,
    po_match: POMatchResult,
    comparison: Optional[Dict[str, Any]],
    recalculation: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Tool 6: Classify discrepancies by type & severity, attach evidence, and compute decision."""
    discrepancies = classify_and_collect_discrepancies(
        validation=validation,
        po_match=po_match,
        comparison=comparison,
        recalculation=recalculation,
    )
    decision, summary, needs_human_review = decide_verification_outcome(
        validation=validation,
        po_match=po_match,
        discrepancies=discrepancies,
    )
    return {
        "discrepancies": discrepancies,
        "decision": decision,
        "summary": summary,
        "needs_human_review": needs_human_review,
    }


def generate_verification_report(
    invoice: Invoice,
    extracted: Optional[ExtractedInvoiceSchema],
    po_match: Optional[POMatchResult],
    comparison: Optional[Dict[str, Any]],
    recalculation: Optional[Dict[str, Any]],
    discrepancies: List[Dict[str, Any]],
    decision: str,
    summary: str,
    execution_trace: List[Dict[str, Any]],
    human_reviews: List[Dict[str, Any]],
    report_dir: Path | None = None,
) -> Dict[str, str]:
    """Tool 7: Generate downloadable JSON and ReportLab PDF verification reports."""
    po_data = None
    if po_match and po_match.matched_po:
        po = po_match.matched_po
        po_data = {
            "po_number": po.po_number,
            "vendor_name": po.vendor.name if po.vendor else None,
            "po_date": po.po_date,
            "currency": po.currency,
            "expected_subtotal": str(po.expected_subtotal),
            "expected_tax": str(po.expected_tax),
            "expected_total": str(po.expected_total),
        }

    payload = {
        "report_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "invoice_id": invoice.id,
        "decision": decision,
        "summary": summary,
        "extraction_method": extracted.method if extracted else (invoice.extraction_method or "failed"),
        "is_fallback_extraction": extracted.is_fallback if extracted else True,
        "extraction_confidence": extracted.overall_confidence if extracted else 0.0,
        "po_match_status": po_match.status if po_match else "NOT_APPLICABLE",
        "invoice": {
            "filename": invoice.filename,
            "invoice_number": extracted.invoice_number if extracted else invoice.invoice_number,
            "invoice_date": extracted.invoice_date if extracted else invoice.invoice_date,
            "due_date": extracted.due_date if extracted else invoice.due_date,
            "vendor_name": extracted.vendor_name if extracted else invoice.vendor_name,
            "vendor_tax_id": extracted.vendor_tax_id if extracted else invoice.vendor_tax_id,
            "po_number": extracted.po_number if extracted else invoice.po_number,
            "currency": extracted.currency if extracted else invoice.currency,
            "subtotal": str(extracted.subtotal) if extracted and extracted.subtotal is not None else None,
            "discount": str(extracted.discount) if extracted and extracted.discount is not None else None,
            "tax_amount": str(extracted.tax_amount) if extracted and extracted.tax_amount is not None else None,
            "final_amount": str(extracted.final_amount) if extracted and extracted.final_amount is not None else None,
        },
        "purchase_order": po_data,
        "comparison": comparison,
        "recalculation": recalculation,
        "discrepancies": discrepancies,
        "execution_trace": execution_trace,
        "human_reviews": human_reviews,
    }

    pdf_path = generate_pdf_report(invoice.id, payload, report_dir)
    json_path = generate_json_report(invoice.id, payload, report_dir)
    return {"json_path": json_path, "pdf_path": pdf_path}


def request_human_review(
    db: Session,
    invoice_id: int,
    original_decision: str,
    escalation_reason: str,
    missing_fields: List[str],
    evidence_summary: List[Dict[str, Any]],
) -> HumanReviewRecord:
    """Tool 8: Create a persistent human review case with escalation reason and evidence."""
    record = HumanReviewRecord(
        invoice_id=invoice_id,
        original_agent_decision=original_decision,
        escalation_reason=escalation_reason,
        missing_fields=missing_fields,
        evidence_summary=evidence_summary,
        status="PENDING",
    )
    db.add(record)
    db.flush()
    return record


def build_default_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register("extract_invoice", extract_invoice)
    registry.register("validate_invoice", validate_invoice)
    registry.register("retrieve_purchase_order", retrieve_purchase_order)
    registry.register("compare_invoice_with_po", compare_invoice_with_po)
    registry.register("recalculate_invoice", recalculate_invoice)
    registry.register("classify_discrepancies", classify_discrepancies)
    registry.register("generate_verification_report", generate_verification_report)
    registry.register("request_human_review", request_human_review)
    return registry
