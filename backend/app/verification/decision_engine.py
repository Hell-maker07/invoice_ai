from typing import Any, Dict, List, Optional

from app.verification.guardrails import ValidationReport
from app.verification.matcher import POMatchResult


def classify_and_collect_discrepancies(
    validation: ValidationReport,
    po_match: POMatchResult,
    comparison: Optional[Dict[str, Any]],
    recalculation: Optional[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Collect and classify all verified discrepancies across validation, PO comparison,
    and deterministic Decimal arithmetic recalculation.
    """
    discrepancies: List[Dict[str, Any]] = []
    if validation.low_confidence or "PROMPT_INJECTION_DETECTED" in validation.guardrail_flags:
        return discrepancies

    # 1. Invalid data issues (Guardrail #6)
    discrepancies.extend(validation.invalid_data_issues)

    # 2. Duplicate invoice (Guardrail #5)
    if validation.is_duplicate:
        discrepancies.append(
            {
                "discrepancy_type": "DUPLICATE_INVOICE",
                "severity": "CRITICAL",
                "field_name": "invoice_number",
                "expected_value": "Unique invoice number per vendor",
                "actual_value": f"Matches existing Invoice #{validation.duplicate_invoice_id}",
                "difference": "Duplicate submission",
                "evidence": f"Same vendor and invoice number already persisted in Invoice #{validation.duplicate_invoice_id}.",
                "explanation": "Duplicate vendor + invoice number detected. Potential double-billing risk.",
            }
        )

    # 3. PO comparison findings
    if comparison and comparison.get("findings"):
        discrepancies.extend(comparison["findings"])

    # Recalculation findings require the line data needed to do the math.
    if recalculation and "line_items" not in validation.missing_fields:
        for line_rec in recalculation.get("line_recalculations", []):
            if line_rec.get("extracted_line_total") is not None and not line_rec.get("within_tolerance"):
                discrepancies.append(
                    {
                        "discrepancy_type": "LINE_TOTAL_MISMATCH",
                        "severity": "HIGH",
                        "field_name": f"line_total:{line_rec.get('sku') or line_rec.get('description')}",
                        "expected_value": line_rec["expected_line_total"],
                        "actual_value": line_rec["extracted_line_total"],
                        "difference": line_rec["difference"],
                        "evidence": (
                            f"{line_rec['quantity']} x {line_rec['unit_price']} - {line_rec['line_discount']} "
                            f"= {line_rec['expected_line_total']}, invoice states {line_rec['extracted_line_total']}"
                        ),
                        "explanation": f"Recalculated line total ({line_rec['expected_line_total']}) disagrees with invoice ({line_rec['extracted_line_total']}).",
                    }
                )

        if recalculation.get("extracted_subtotal") is not None and not recalculation.get("subtotal_within_tolerance"):
            discrepancies.append(
                {
                    "discrepancy_type": "SUBTOTAL_MISMATCH",
                    "severity": "HIGH",
                    "field_name": "subtotal",
                    "expected_value": recalculation["recalculated_subtotal"],
                    "actual_value": recalculation["extracted_subtotal"],
                    "difference": recalculation["subtotal_difference"],
                    "evidence": f"Sum of line totals is {recalculation['recalculated_subtotal']}, invoice subtotal is {recalculation['extracted_subtotal']}.",
                    "explanation": f"Invoice subtotal ({recalculation['extracted_subtotal']}) does not match recalculated line sum ({recalculation['recalculated_subtotal']}).",
                }
            )

        if recalculation.get("gst_component_mismatch"):
            discrepancies.append(
                {
                    "discrepancy_type": "TAX_MISMATCH",
                    "severity": "HIGH",
                    "field_name": "tax_components",
                    "expected_value": recalculation.get("extracted_tax"),
                    "actual_value": recalculation.get("gst_component_sum"),
                    "difference": "CGST+SGST+IGST mismatch",
                    "evidence": f"Tax components sum to {recalculation.get('gst_component_sum')}, total tax states {recalculation.get('extracted_tax')}.",
                    "explanation": "GST components (CGST/SGST/IGST) do not sum to stated total tax.",
                }
            )
        elif recalculation.get("extracted_tax") is not None and not recalculation.get("tax_within_tolerance"):
            discrepancies.append(
                {
                    "discrepancy_type": "TAX_MISMATCH",
                    "severity": "HIGH",
                    "field_name": "tax_amount",
                    "expected_value": recalculation["recalculated_tax"],
                    "actual_value": recalculation["extracted_tax"],
                    "difference": recalculation["tax_difference"],
                    "evidence": f"Expected tax ({recalculation['tax_source']}) is {recalculation['recalculated_tax']}, invoice states {recalculation['extracted_tax']}.",
                    "explanation": f"Invoice tax ({recalculation['extracted_tax']}) differs from recalculated tax ({recalculation['recalculated_tax']}).",
                }
            )

        if recalculation.get("extracted_final_amount") is not None and not recalculation.get("final_within_tolerance"):
            discrepancies.append(
                {
                    "discrepancy_type": "FINAL_AMOUNT_MISMATCH",
                    "severity": "CRITICAL",
                    "field_name": "final_amount",
                    "expected_value": recalculation["recalculated_total"],
                    "actual_value": recalculation["extracted_final_amount"],
                    "difference": recalculation["final_difference"],
                    "evidence": f"Recalculated payable total is {recalculation['recalculated_total']}, invoice claims {recalculation['extracted_final_amount']}.",
                    "explanation": f"Final invoice amount ({recalculation['extracted_final_amount']}) does not match recalculated total ({recalculation['recalculated_total']}).",
                }
            )

    return discrepancies


def decide_verification_outcome(
    validation: ValidationReport,
    po_match: POMatchResult,
    discrepancies: List[Dict[str, Any]],
) -> tuple[str, str, bool]:
    """
    Returns (decision, summary, needs_human_review).
    Review unreliable extractions before deciding on financial evidence.
    """
    if "PROMPT_INJECTION_DETECTED" in validation.guardrail_flags:
        return (
            "REVIEW REQUIRED",
            "The document contains instructions directed at the verification system. A reviewer must confirm the source evidence.",
            True,
        )

    if validation.low_confidence:
        return (
            "REVIEW REQUIRED",
            "Extraction confidence is below the minimum threshold. Routed to human review to avoid false verification or discrepancy.",
            True,
        )

    if validation.is_duplicate:
        return (
            "DISCREPANCY DETECTED",
            f"Duplicate invoice detected (matches Invoice #{validation.duplicate_invoice_id}). Escalated for review.",
            True,
        )

    if validation.invalid_data_issues:
        types = ", ".join(d["discrepancy_type"] for d in validation.invalid_data_issues)
        return (
            "DISCREPANCY DETECTED",
            f"Invalid invoice data detected ({types}). Cannot safely approve.",
            True,
        )

    if validation.missing_fields:
        return (
            "REVIEW REQUIRED",
            f"Mandatory invoice fields are missing ({', '.join(validation.missing_fields)}). Escalated for human review.",
            True,
        )

    if po_match.status in ("NO_MATCH", "AMBIGUOUS", "MISSING_PO_REF"):
        return (
            "REVIEW REQUIRED",
            po_match.notes or f"Purchase order could not be unambiguously matched ({po_match.status}).",
            True,
        )

    if discrepancies:
        types = sorted({d["discrepancy_type"] for d in discrepancies})
        return (
            "DISCREPANCY DETECTED",
            f"Detected {len(discrepancies)} discrepancy/discrepancies ({', '.join(types)}) against PO {po_match.matched_po.po_number if po_match.matched_po else 'N/A'}.",
            True,
        )

    return (
        "VERIFIED",
        f"All fields, line items, and Decimal recalculations verified within tolerance against PO {po_match.matched_po.po_number}. Safe to recommend approval.",
        False,
    )
