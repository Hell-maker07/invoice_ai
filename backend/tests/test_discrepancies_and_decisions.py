from decimal import Decimal
from app.models.models import Invoice, PurchaseOrder
from app.schemas.extraction import ExtractedInvoiceSchema, ExtractedLineItem
from app.verification.comparator import compare_invoice_and_po
from app.verification.decision_engine import (
    classify_and_collect_discrepancies,
    decide_verification_outcome,
)
from app.verification.guardrails import validate_invoice_data
from app.verification.matcher import lookup_purchase_order
from app.verification.arithmetic import recalculate_invoice_financials


def test_quantity_and_price_discrepancy_classification(db_session):
    po = db_session.query(PurchaseOrder).filter(PurchaseOrder.po_number == "PO-2026-1001").first()
    ext = ExtractedInvoiceSchema(
        invoice_number="INV-DISC-1",
        invoice_date="2026-11-20",
        vendor_name="Apex Industrial Supplies Ltd.",
        po_number="PO-2026-1001",
        currency="USD",
        subtotal=Decimal("3275.00"),
        discount=Decimal("0.00"),
        tax_amount=Decimal("262.00"),
        final_amount=Decimal("3537.00"),
        overall_confidence=0.95,
        line_items=[
            ExtractedLineItem(sku="SKU-IND-101", description="Industrial Hydraulic Valve 2-Inch", quantity=Decimal("14"), unit_price=Decimal("125.00"), line_total=Decimal("1750.00")),
            ExtractedLineItem(sku="SKU-IND-204", description="Stainless Steel Pressure Gauge", quantity=Decimal("25"), unit_price=Decimal("32.00"), line_total=Decimal("800.00")),
            ExtractedLineItem(sku="SKU-IND-309", description="High-Temp Silicone Gasket Kit", quantity=Decimal("50"), unit_price=Decimal("14.50"), line_total=Decimal("725.00")),
        ],
    )
    val = validate_invoice_data(db_session, 999, ext)
    po_match = lookup_purchase_order(db_session, ext)
    comp = compare_invoice_and_po(ext, po)
    recalc = recalculate_invoice_financials(ext, po)
    discs = classify_and_collect_discrepancies(val, po_match, comp, recalc)
    decision, _, review = decide_verification_outcome(val, po_match, discs)

    assert decision == "DISCREPANCY DETECTED"
    assert review is True
    assert any(d["discrepancy_type"] == "QUANTITY_MISMATCH" for d in discs)


def test_low_confidence_never_becomes_discrepancy(db_session):
    ext = ExtractedInvoiceSchema(
        invoice_number="INV-LOW-1",
        invoice_date="2026-11-20",
        vendor_name="Apex Industrial Supplies Ltd.",
        po_number="PO-2026-1001",
        currency="USD",
        subtotal=Decimal("999.00"),
        final_amount=Decimal("999.00"),
        overall_confidence=0.42,  # below 0.72 threshold
        line_items=[
            ExtractedLineItem(sku="SKU-IND-101", description="Industrial Hydraulic Valve 2-Inch", quantity=Decimal("10"), unit_price=Decimal("125.00"), line_total=Decimal("1250.00")),
        ],
    )
    val = validate_invoice_data(db_session, 999, ext)
    po_match = lookup_purchase_order(db_session, ext)
    discs = classify_and_collect_discrepancies(val, po_match, None, None)
    decision, _, review = decide_verification_outcome(val, po_match, discs)

    assert decision == "REVIEW REQUIRED"
    assert review is True
    assert discs == []


def test_duplicate_invoice_guardrail(db_session):
    prior = Invoice(
        filename="prev.pdf",
        file_path="/tmp/prev.pdf",
        file_type="PDF",
        invoice_number="INV-DUP-1",
        vendor_name="Apex Industrial Supplies Ltd.",
        status="COMPLETED",
    )
    db_session.add(prior)
    db_session.commit()

    ext = ExtractedInvoiceSchema(
        invoice_number="INV-DUP-1",
        invoice_date="2026-11-20",
        vendor_name="Apex Industrial Supplies Ltd.",
        po_number="PO-2026-1001",
        currency="USD",
        final_amount=Decimal("2997.00"),
        overall_confidence=0.95,
        line_items=[
            ExtractedLineItem(sku="SKU-IND-101", description="Industrial Hydraulic Valve 2-Inch", quantity=Decimal("10"), unit_price=Decimal("125.00"), line_total=Decimal("1250.00")),
        ],
    )
    val = validate_invoice_data(db_session, 9999, ext)
    assert val.is_duplicate is True
    assert "DUPLICATE_INVOICE" in val.guardrail_flags


def test_detected_directive_requires_human_review(db_session):
    extracted = ExtractedInvoiceSchema(
        po_number="PO-2026-1001",
        overall_confidence=0.99,
        prompt_injection_detected=True,
    )
    validation = validate_invoice_data(db_session, 999, extracted)
    po_match = lookup_purchase_order(db_session, extracted)
    decision, reason, review = decide_verification_outcome(validation, po_match, [])

    assert decision == "REVIEW REQUIRED"
    assert "verification system" in reason
    assert review


def test_conflicting_sku_cannot_match_by_description(db_session):
    po = db_session.query(PurchaseOrder).filter_by(po_number="PO-2026-1001").one()
    item = po.items[0]
    extracted = ExtractedInvoiceSchema(
        line_items=[
            ExtractedLineItem(
                sku="SKU-OTHER",
                description=item.description,
                quantity=item.ordered_quantity,
                unit_price=item.unit_price,
            )
        ]
    )
    result = compare_invoice_and_po(extracted, po)
    assert result["line_comparisons"][0]["status"] == "UNEXPECTED_ITEM"
