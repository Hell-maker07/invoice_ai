from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from app.config import settings
from app.models.models import PurchaseOrder
from app.schemas.extraction import ExtractedInvoiceSchema


ZERO = Decimal("0.00")


def get_currency_quantum(currency: Optional[str]) -> Decimal:
    if (currency or "").upper() == "JPY":
        return Decimal("1")
    return Decimal("0.01")


def round_currency(value: Decimal, currency: Optional[str] = "USD") -> Decimal:
    quantum = get_currency_quantum(currency)
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def recalculate_invoice_financials(
    extracted: ExtractedInvoiceSchema,
    matched_po: Optional[PurchaseOrder] = None,
) -> Dict[str, Any]:
    """
    Guardrail #3 (Arithmetic Guardrail):
    Independently recalculate all line totals, subtotal, discount, taxes, and final
    amount using Python Decimal arithmetic. Never trust LLM-extracted totals blindly.
    """
    currency = extracted.currency or (matched_po.currency if matched_po else "USD")
    amt_tol = Decimal(str(settings.AMOUNT_TOLERANCE_ABS))
    tax_tol = Decimal(str(settings.TAX_TOLERANCE_ABS))

    line_recalculations: List[Dict[str, Any]] = []
    subtotal = Decimal("0")
    line_tax_accum = Decimal("0")
    has_explicit_line_tax = False

    for idx, item in enumerate(extracted.line_items):
        qty = item.quantity if item.quantity is not None else Decimal("0")
        price = item.unit_price if item.unit_price is not None else Decimal("0")
        line_disc = item.discount if item.discount is not None else Decimal("0")

        expected_line_total = round_currency(qty * price - line_disc, currency)
        extracted_line_total = (
            round_currency(item.line_total, currency)
            if item.line_total is not None
            else None
        )
        line_diff = (
            (extracted_line_total - expected_line_total)
            if extracted_line_total is not None
            else None
        )
        line_matches = (
            abs(line_diff) <= amt_tol if line_diff is not None else False
        )

        subtotal += expected_line_total

        rate = item.tax_rate
        if rate is not None:
            has_explicit_line_tax = True
            line_tax_accum += expected_line_total * rate

        line_recalculations.append(
            {
                "index": idx,
                "sku": item.sku,
                "description": item.description,
                "quantity": str(qty),
                "unit_price": str(price),
                "line_discount": str(line_disc),
                "expected_line_total": str(expected_line_total),
                "extracted_line_total": str(extracted_line_total) if extracted_line_total is not None else None,
                "difference": str(line_diff) if line_diff is not None else None,
                "within_tolerance": line_matches,
            }
        )

    recalculated_subtotal = round_currency(subtotal, currency)
    invoice_discount = (
        round_currency(extracted.discount, currency)
        if extracted.discount is not None
        else Decimal("0.00")
    )

    # Determine expected discount: if PO exists and invoice omitted discount while PO has one, flag in comparator;
    # for arithmetic recalculation of the invoice itself, apply invoice_discount (or PO discount if checking PO expected).
    taxable_base = max(Decimal("0.00"), recalculated_subtotal - invoice_discount)

    # Determine expected tax rate
    if matched_po is not None and matched_po.tax_rate is not None:
        po_tax_rate = Decimal(str(matched_po.tax_rate))
        recalculated_tax = round_currency(taxable_base * po_tax_rate, currency)
        tax_source = f"PO tax rate ({(po_tax_rate * 100):.2f}%)"
    elif has_explicit_line_tax:
        # Apply invoice-level discount proportionally if present
        if recalculated_subtotal > Decimal("0") and invoice_discount > Decimal("0"):
            discount_factor = taxable_base / recalculated_subtotal
            recalculated_tax = round_currency(line_tax_accum * discount_factor, currency)
        else:
            recalculated_tax = round_currency(line_tax_accum, currency)
        tax_source = "Extracted line item tax rates"
    elif extracted.tax_amount is not None:
        recalculated_tax = round_currency(extracted.tax_amount, currency)
        tax_source = "Extracted invoice tax (no PO or line tax rate available)"
    else:
        recalculated_tax = Decimal("0.00")
        tax_source = "Default zero tax"

    recalculated_total = round_currency(
        taxable_base + recalculated_tax, currency
    )

    # Compare against extracted summary fields
    subtotal_diff = (
        round_currency(extracted.subtotal, currency) - recalculated_subtotal
        if extracted.subtotal is not None
        else None
    )
    tax_diff = (
        round_currency(extracted.tax_amount, currency) - recalculated_tax
        if extracted.tax_amount is not None
        else None
    )
    final_diff = (
        round_currency(extracted.final_amount, currency) - recalculated_total
        if extracted.final_amount is not None
        else None
    )

    # Check CGST + SGST + IGST consistency if provided
    gst_component_sum = None
    gst_component_mismatch = False
    if any(x is not None for x in (extracted.cgst, extracted.sgst, extracted.igst)):
        gst_component_sum = round_currency(
            (extracted.cgst or Decimal("0"))
            + (extracted.sgst or Decimal("0"))
            + (extracted.igst or Decimal("0")),
            currency,
        )
        if extracted.tax_amount is not None and abs(gst_component_sum - round_currency(extracted.tax_amount, currency)) > tax_tol:
            gst_component_mismatch = True

    return {
        "currency": currency,
        "line_recalculations": line_recalculations,
        "recalculated_subtotal": str(recalculated_subtotal),
        "extracted_subtotal": str(extracted.subtotal) if extracted.subtotal is not None else None,
        "subtotal_difference": str(subtotal_diff) if subtotal_diff is not None else None,
        "subtotal_within_tolerance": subtotal_diff is not None and abs(subtotal_diff) <= amt_tol,
        "invoice_discount": str(invoice_discount),
        "recalculated_tax": str(recalculated_tax),
        "extracted_tax": str(extracted.tax_amount) if extracted.tax_amount is not None else None,
        "tax_difference": str(tax_diff) if tax_diff is not None else None,
        "tax_within_tolerance": tax_diff is not None and abs(tax_diff) <= tax_tol,
        "tax_source": tax_source,
        "gst_component_sum": str(gst_component_sum) if gst_component_sum is not None else None,
        "gst_component_mismatch": gst_component_mismatch,
        "recalculated_total": str(recalculated_total),
        "extracted_final_amount": str(extracted.final_amount) if extracted.final_amount is not None else None,
        "final_difference": str(final_diff) if final_diff is not None else None,
        "final_within_tolerance": final_diff is not None and abs(final_diff) <= amt_tol,
    }
