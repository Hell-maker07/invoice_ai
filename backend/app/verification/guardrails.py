from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
import re
from typing import List, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.models.models import Invoice
from app.schemas.extraction import ExtractedInvoiceSchema
from app.verification.matcher import normalize_text


@dataclass
class ValidationReport:
    is_valid: bool
    missing_fields: List[str] = field(default_factory=list)
    invalid_data_issues: List[dict] = field(default_factory=list)
    low_confidence: bool = False
    is_duplicate: bool = False
    duplicate_invoice_id: Optional[int] = None
    guardrail_flags: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def _is_valid_date(date_str: Optional[str]) -> bool:
    if not date_str:
        return False
    s = date_str.strip()
    formats = ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%d-%m-%Y", "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y")
    for fmt in formats:
        try:
            datetime.strptime(s, fmt)
            return True
        except ValueError:
            continue
    return False


def validate_invoice_data(
    db: Session,
    current_invoice_id: int,
    extracted: ExtractedInvoiceSchema,
) -> ValidationReport:
    """
    Runs Guardrails #1 (Missing Field), #2 (Low Confidence), #5 (Duplicate Invoice),
    #6 (Invalid Data), and #8 (Prompt Injection) checks.
    """
    missing_fields: List[str] = []
    invalid_data_issues: List[dict] = []
    guardrail_flags: List[str] = []
    warnings: List[str] = list(extracted.warnings)

    # Guardrail #8: Prompt injection
    if extracted.prompt_injection_detected:
        guardrail_flags.append("PROMPT_INJECTION_DETECTED")
        warnings.append("Prompt injection attempt detected and sanitized in document.")

    # Guardrail #1: Mandatory fields
    if not extracted.invoice_number:
        missing_fields.append("invoice_number")
    if not extracted.invoice_date:
        missing_fields.append("invoice_date")
    if not extracted.vendor_name:
        missing_fields.append("vendor_name")
    if not extracted.po_number:
        missing_fields.append("po_number")
    if extracted.final_amount is None:
        missing_fields.append("final_amount")
    if extracted.subtotal is None:
        missing_fields.append("subtotal")
    if not extracted.currency:
        missing_fields.append("currency")
    if not extracted.line_items:
        missing_fields.append("line_items")

    if missing_fields:
        guardrail_flags.append("MISSING_REQUIRED_FIELDS")

    # Guardrail #2: Low extraction confidence
    low_confidence = extracted.overall_confidence < settings.MIN_EXTRACTION_CONFIDENCE
    if low_confidence:
        guardrail_flags.append("LOW_EXTRACTION_CONFIDENCE")
        warnings.append(
            f"Extraction confidence {extracted.overall_confidence:.2f} is below threshold "
            f"{settings.MIN_EXTRACTION_CONFIDENCE:.2f}."
        )

    # Guardrail #6: Invalid data checks
    if extracted.invoice_date and not _is_valid_date(extracted.invoice_date):
        guardrail_flags.append("INVALID_DATA")
        invalid_data_issues.append(
            {
                "discrepancy_type": "INVALID_DATE",
                "severity": "MEDIUM",
                "field_name": "invoice_date",
                "expected_value": "Valid calendar date (e.g., YYYY-MM-DD)",
                "actual_value": extracted.invoice_date,
                "difference": "Malformed date",
                "evidence": f"Extracted invoice_date='{extracted.invoice_date}'",
                "explanation": f"Invoice date '{extracted.invoice_date}' is not a valid recognizable date.",
            }
        )

    if extracted.currency and extracted.currency.upper() not in settings.SUPPORTED_CURRENCIES:
        guardrail_flags.append("UNSUPPORTED_CURRENCY")
        invalid_data_issues.append(
            {
                "discrepancy_type": "UNSUPPORTED_CURRENCY",
                "severity": "HIGH",
                "field_name": "currency",
                "expected_value": ", ".join(settings.SUPPORTED_CURRENCIES),
                "actual_value": extracted.currency,
                "difference": "Unsupported currency code",
                "evidence": f"Extracted currency='{extracted.currency}'",
                "explanation": f"Currency '{extracted.currency}' is not in supported currencies.",
            }
        )

    if extracted.final_amount is not None and extracted.final_amount < Decimal("0"):
        guardrail_flags.append("INVALID_DATA")
        invalid_data_issues.append(
            {
                "discrepancy_type": "INVALID_AMOUNT",
                "severity": "HIGH",
                "field_name": "final_amount",
                "expected_value": ">= 0.00",
                "actual_value": str(extracted.final_amount),
                "difference": str(extracted.final_amount),
                "evidence": f"Negative final amount {extracted.final_amount}",
                "explanation": "Invoice final amount cannot be negative.",
            }
        )

    for idx, item in enumerate(extracted.line_items):
        if item.quantity is None or item.quantity <= Decimal("0"):
            guardrail_flags.append("INVALID_DATA")
            invalid_data_issues.append(
                {
                    "discrepancy_type": "INVALID_QUANTITY",
                    "severity": "HIGH",
                    "field_name": f"line_items[{idx}].quantity",
                    "expected_value": "> 0",
                    "actual_value": str(item.quantity),
                    "difference": "Invalid non-positive quantity",
                    "evidence": item.source_evidence or f"Item '{item.description}' qty={item.quantity}",
                    "explanation": f"Line item '{item.description}' has invalid quantity ({item.quantity}).",
                }
            )
        if item.unit_price is None or item.unit_price < Decimal("0"):
            guardrail_flags.append("INVALID_DATA")
            invalid_data_issues.append(
                {
                    "discrepancy_type": "INVALID_UNIT_PRICE",
                    "severity": "HIGH",
                    "field_name": f"line_items[{idx}].unit_price",
                    "expected_value": ">= 0.00",
                    "actual_value": str(item.unit_price),
                    "difference": "Negative or missing unit price",
                    "evidence": item.source_evidence or f"Item '{item.description}' unit_price={item.unit_price}",
                    "explanation": f"Line item '{item.description}' has invalid unit price ({item.unit_price}).",
                }
            )

    # Guardrail #5: Duplicate invoice detection (same vendor + invoice_number)
    is_duplicate = False
    duplicate_invoice_id = None
    if extracted.invoice_number and extracted.vendor_name:
        norm_inv_num = re.sub(r"\s+", "", extracted.invoice_number.strip().upper())
        norm_vendor = normalize_text(extracted.vendor_name)
        existing_invoices = (
            db.query(Invoice)
            .filter(Invoice.id != current_invoice_id, Invoice.status != "FAILED")
            .all()
        )
        for inv in existing_invoices:
            if not inv.invoice_number or not inv.vendor_name:
                continue
            other_num = re.sub(r"\s+", "", inv.invoice_number.strip().upper())
            other_vendor = normalize_text(inv.vendor_name)
            if other_num == norm_inv_num and other_vendor == norm_vendor:
                is_duplicate = True
                duplicate_invoice_id = inv.id
                guardrail_flags.append("DUPLICATE_INVOICE")
                break

    is_valid = not (
        missing_fields
        or invalid_data_issues
        or low_confidence
        or is_duplicate
        or extracted.prompt_injection_detected
    )
    return ValidationReport(
        is_valid=is_valid,
        missing_fields=missing_fields,
        invalid_data_issues=invalid_data_issues,
        low_confidence=low_confidence,
        is_duplicate=is_duplicate,
        duplicate_invoice_id=duplicate_invoice_id,
        guardrail_flags=sorted(set(guardrail_flags)),
        warnings=warnings,
    )
