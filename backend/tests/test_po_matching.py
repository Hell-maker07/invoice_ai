from app.schemas.extraction import ExtractedInvoiceSchema, ExtractedLineItem
from app.verification.matcher import lookup_purchase_order


def test_exact_po_match(db_session):
    ext = ExtractedInvoiceSchema(po_number="PO-2026-1001", vendor_name="Apex Industrial Supplies Ltd.")
    res = lookup_purchase_order(db_session, ext)
    assert res.status == "EXACT_MATCH"
    assert res.matched_po is not None
    assert res.matched_po.po_number == "PO-2026-1001"


def test_unmatched_po(db_session):
    ext = ExtractedInvoiceSchema(po_number="PO-2026-9999", vendor_name="Apex Industrial Supplies Ltd.")
    res = lookup_purchase_order(db_session, ext)
    assert res.status == "NO_MATCH"
    assert res.matched_po is None


def test_ambiguous_po_refuses_to_guess(db_session):
    ext = ExtractedInvoiceSchema(
        po_number=None,
        vendor_name="Meridian Office Logistics",
        line_items=[ExtractedLineItem(sku="SKU-MOL-11", description="Ergonomic Mesh Task Chair")],
    )
    res = lookup_purchase_order(db_session, ext, allow_alternative_lookup=True)
    assert res.status == "AMBIGUOUS"
    assert res.matched_po is None
    assert set(res.candidate_po_numbers) == {"PO-2026-4001", "PO-2026-4002"}
