from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.config import settings
from app.models.models import PurchaseOrder, PurchaseOrderItem
from app.schemas.extraction import ExtractedInvoiceSchema, ExtractedLineItem
from app.verification.arithmetic import round_currency
from app.verification.matcher import token_similarity


def _match_po_item(
    inv_item: ExtractedLineItem, po_items: List[PurchaseOrderItem], used_po_ids: set
) -> Optional[PurchaseOrderItem]:
    # An explicit, conflicting SKU cannot be replaced by a description match.
    if inv_item.sku:
        inv_sku = inv_item.sku.strip().upper()
        for po_item in po_items:
            if po_item.id in used_po_ids:
                continue
            if po_item.sku and po_item.sku.strip().upper() == inv_sku:
                return po_item

    # 2. Best description similarity >= 0.5
    best_item = None
    best_score = 0.0
    for po_item in po_items:
        if po_item.id in used_po_ids:
            continue
        if inv_item.sku and po_item.sku:
            continue
        score = token_similarity(inv_item.description, po_item.description)
        if score >= 0.5 and score > best_score:
            best_score = score
            best_item = po_item
    return best_item


def compare_invoice_and_po(
    extracted: ExtractedInvoiceSchema,
    po: PurchaseOrder,
) -> Dict[str, Any]:
    """Compare vendor, currency, discount, and every line item between Invoice and PO."""
    findings: List[Dict[str, Any]] = []
    line_comparisons: List[Dict[str, Any]] = []

    po_vendor_name = po.vendor.name if po.vendor else ""
    vendor_sim = token_similarity(extracted.vendor_name, po_vendor_name)
    vendor_match = vendor_sim >= 0.65

    if extracted.vendor_name and not vendor_match:
        findings.append(
            {
                "discrepancy_type": "VENDOR_MISMATCH",
                "severity": "HIGH",
                "field_name": "vendor_name",
                "expected_value": po_vendor_name,
                "actual_value": extracted.vendor_name,
                "difference": f"Similarity {vendor_sim:.2f}",
                "evidence": f"PO {po.po_number} belongs to '{po_vendor_name}', invoice specifies '{extracted.vendor_name}'.",
                "explanation": f"Invoice vendor '{extracted.vendor_name}' does not match PO vendor '{po_vendor_name}'.",
            }
        )

    # Currency check
    currency_match = True
    if extracted.currency and extracted.currency.upper() != po.currency.upper():
        currency_match = False
        findings.append(
            {
                "discrepancy_type": "CURRENCY_MISMATCH",
                "severity": "HIGH",
                "field_name": "currency",
                "expected_value": po.currency,
                "actual_value": extracted.currency,
                "difference": f"{po.currency} vs {extracted.currency}",
                "evidence": f"PO {po.po_number} currency is {po.currency}, invoice billed in {extracted.currency}.",
                "explanation": f"Invoice currency ({extracted.currency}) differs from PO currency ({po.currency}).",
            }
        )

    # Discount check against PO expected discount
    po_discount = round_currency(Decimal(str(po.discount_amount)), po.currency)
    inv_discount = round_currency(extracted.discount or Decimal("0"), po.currency)
    amt_tol = Decimal(str(settings.AMOUNT_TOLERANCE_ABS))
    if abs(inv_discount - po_discount) > amt_tol:
        findings.append(
            {
                "discrepancy_type": "DISCOUNT_MISMATCH",
                "severity": "MEDIUM" if inv_discount > po_discount else "HIGH",
                "field_name": "discount",
                "expected_value": str(po_discount),
                "actual_value": str(inv_discount),
                "difference": str(inv_discount - po_discount),
                "evidence": f"PO {po.po_number} specifies discount {po_discount}, invoice shows {inv_discount}.",
                "explanation": f"Invoice discount ({inv_discount}) does not match PO discount ({po_discount}).",
            }
        )

    qty_tol = Decimal(str(settings.QUANTITY_TOLERANCE_ABS))
    price_tol_pct = Decimal(str(settings.PRICE_TOLERANCE_PCT))

    used_po_ids = set()
    for inv_item in extracted.line_items:
        matched_po_item = _match_po_item(inv_item, po.items, used_po_ids)
        if matched_po_item is None:
            findings.append(
                {
                    "discrepancy_type": "UNEXPECTED_LINE_ITEM",
                    "severity": "HIGH",
                    "field_name": f"line_item:{inv_item.sku or inv_item.description}",
                    "expected_value": "Not in PO",
                    "actual_value": f"{inv_item.description} (qty={inv_item.quantity}, total={inv_item.line_total})",
                    "difference": str(inv_item.line_total or "N/A"),
                    "evidence": inv_item.source_evidence or inv_item.description,
                    "explanation": f"Line item '{inv_item.description}' ({inv_item.sku or 'no SKU'}) does not exist on PO {po.po_number}.",
                }
            )
            line_comparisons.append(
                {
                    "sku": inv_item.sku,
                    "description": inv_item.description,
                    "status": "UNEXPECTED_ITEM",
                    "po_qty": None,
                    "inv_qty": str(inv_item.quantity),
                    "po_unit_price": None,
                    "inv_unit_price": str(inv_item.unit_price),
                    "po_line_total": None,
                    "inv_line_total": str(inv_item.line_total),
                }
            )
            continue

        used_po_ids.add(matched_po_item.id)
        po_qty = Decimal(str(matched_po_item.ordered_quantity))
        po_price = round_currency(Decimal(str(matched_po_item.unit_price)), po.currency)
        po_line_total = round_currency(Decimal(str(matched_po_item.line_total)), po.currency)

        inv_qty = inv_item.quantity
        inv_price = round_currency(inv_item.unit_price, po.currency) if inv_item.unit_price is not None else None
        inv_line_total = round_currency(inv_item.line_total, po.currency) if inv_item.line_total is not None else None

        item_status = "MATCHED"

        if inv_qty is not None and inv_qty > Decimal("0") and abs(inv_qty - po_qty) > qty_tol:
            item_status = "MISMATCH"
            sev = "HIGH" if inv_qty > po_qty else "MEDIUM"
            findings.append(
                {
                    "discrepancy_type": "QUANTITY_MISMATCH",
                    "severity": sev,
                    "field_name": f"quantity:{matched_po_item.sku or matched_po_item.description}",
                    "expected_value": str(po_qty),
                    "actual_value": str(inv_qty),
                    "difference": str(inv_qty - po_qty),
                    "evidence": inv_item.source_evidence or f"PO ordered {po_qty}, invoice billed {inv_qty}",
                    "explanation": (
                        f"Quantity mismatch for '{matched_po_item.description}': "
                        f"PO ordered {po_qty}, invoice billed {inv_qty}."
                    ),
                }
            )

        if inv_price is not None and inv_price >= Decimal("0"):
            allowed_price_diff = max(Decimal("0.01"), po_price * price_tol_pct)
            price_diff = inv_price - po_price
            if abs(price_diff) > allowed_price_diff:
                item_status = "MISMATCH"
                findings.append(
                    {
                        "discrepancy_type": "UNIT_PRICE_MISMATCH",
                        "severity": "HIGH",
                        "field_name": f"unit_price:{matched_po_item.sku or matched_po_item.description}",
                        "expected_value": str(po_price),
                        "actual_value": str(inv_price),
                        "difference": str(price_diff),
                        "evidence": inv_item.source_evidence or f"PO unit price {po_price}, invoice {inv_price}",
                        "explanation": (
                            f"Unit price mismatch for '{matched_po_item.description}': "
                            f"PO price {po_price}, invoice price {inv_price}."
                        ),
                    }
                )

        line_comparisons.append(
            {
                "sku": matched_po_item.sku or inv_item.sku,
                "description": matched_po_item.description,
                "status": item_status,
                "po_qty": str(po_qty),
                "inv_qty": str(inv_qty) if inv_qty is not None else None,
                "po_unit_price": str(po_price),
                "inv_unit_price": str(inv_price) if inv_price is not None else None,
                "po_line_total": str(po_line_total),
                "inv_line_total": str(inv_line_total) if inv_line_total is not None else None,
            }
        )

    # Check missing PO items not invoiced
    for po_item in po.items:
        if po_item.id not in used_po_ids:
            findings.append(
                {
                    "discrepancy_type": "MISSING_LINE_ITEM",
                    "severity": "MEDIUM",
                    "field_name": f"missing_item:{po_item.sku or po_item.description}",
                    "expected_value": f"{po_item.description} (qty={po_item.ordered_quantity})",
                    "actual_value": "Missing from invoice",
                    "difference": str(po_item.line_total),
                    "evidence": f"PO {po.po_number} includes '{po_item.description}' ({po_item.sku}) which is absent on the invoice.",
                    "explanation": f"PO item '{po_item.description}' is missing from the invoice line items.",
                }
            )
            line_comparisons.append(
                {
                    "sku": po_item.sku,
                    "description": po_item.description,
                    "status": "MISSING_ON_INVOICE",
                    "po_qty": str(po_item.ordered_quantity),
                    "inv_qty": None,
                    "po_unit_price": str(po_item.unit_price),
                    "inv_unit_price": None,
                    "po_line_total": str(po_item.line_total),
                    "inv_line_total": None,
                }
            )

    totals = None
    if currency_match and extracted.currency and extracted.final_amount is not None:
        po_total = round_currency(po.expected_total, po.currency)
        invoice_total = round_currency(extracted.final_amount, po.currency)
        totals = {
            "currency": po.currency,
            "purchase_order": str(po_total),
            "invoice": str(invoice_total),
            "difference": str(invoice_total - po_total),
        }

    return {
        "po_number": po.po_number,
        "po_vendor": po_vendor_name,
        "invoice_vendor": extracted.vendor_name,
        "vendor_match": vendor_match,
        "vendor_similarity": round(vendor_sim, 3),
        "currency_match": currency_match,
        "po_currency": po.currency,
        "invoice_currency": extracted.currency,
        "totals": totals,
        "line_comparisons": line_comparisons,
        "findings": findings,
    }
