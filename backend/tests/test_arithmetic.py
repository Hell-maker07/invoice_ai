from decimal import Decimal
from app.models.models import PurchaseOrder
from app.schemas.extraction import ExtractedInvoiceSchema, ExtractedLineItem
from app.verification.arithmetic import recalculate_invoice_financials


def test_decimal_recalculation_exact(db_session):
    po = db_session.query(PurchaseOrder).filter(PurchaseOrder.po_number == "PO-2026-3001").first()
    ext = ExtractedInvoiceSchema(
        currency="USD",
        subtotal=Decimal("2220.00"),
        discount=Decimal("50.00"),
        tax_amount=Decimal("162.75"),
        final_amount=Decimal("2332.75"),
        line_items=[
            ExtractedLineItem(sku="SKU-VPC-01", description="CNC Machined Aluminum Chassis", quantity=Decimal("15"), unit_price=Decimal("88.00"), line_total=Decimal("1320.00")),
            ExtractedLineItem(sku="SKU-VPC-08", description="Anodized Thermal Heat Sink", quantity=Decimal("40"), unit_price=Decimal("22.50"), line_total=Decimal("900.00")),
        ],
    )
    recalc = recalculate_invoice_financials(ext, po)
    assert recalc["recalculated_subtotal"] == "2220.00"
    assert recalc["recalculated_tax"] == "162.75"
    assert recalc["recalculated_total"] == "2332.75"
    assert recalc["subtotal_within_tolerance"] is True
    assert recalc["tax_within_tolerance"] is True
    assert recalc["final_within_tolerance"] is True


def test_rounding_boundary_within_tolerance(db_session):
    po = db_session.query(PurchaseOrder).filter(PurchaseOrder.po_number == "PO-2026-3001").first()
    ext = ExtractedInvoiceSchema(
        currency="USD",
        subtotal=Decimal("2220.00"),
        discount=Decimal("50.00"),
        tax_amount=Decimal("162.77"),  # +0.02 within 0.05 tolerance
        final_amount=Decimal("2332.77"),
        line_items=[
            ExtractedLineItem(sku="SKU-VPC-01", description="CNC Machined Aluminum Chassis", quantity=Decimal("15"), unit_price=Decimal("88.00"), line_total=Decimal("1320.00")),
            ExtractedLineItem(sku="SKU-VPC-08", description="Anodized Thermal Heat Sink", quantity=Decimal("40"), unit_price=Decimal("22.50"), line_total=Decimal("900.00")),
        ],
    )
    recalc = recalculate_invoice_financials(ext, po)
    assert recalc["tax_within_tolerance"] is True
    assert recalc["final_within_tolerance"] is True
