from decimal import Decimal
from sqlalchemy.orm import Session

from app.database.session import Base, engine
from app.models.models import PurchaseOrder, PurchaseOrderItem, Vendor


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def seed_purchase_orders(db: Session) -> None:
    """Seed realistic vendors and purchase orders if the database has no POs yet."""
    if db.query(PurchaseOrder).count() > 0:
        return

    vendors_data = [
        {
            "code": "VEND-APEX",
            "name": "Apex Industrial Supplies Ltd.",
            "tax_id": "27AABCA1234F1Z5",
            "address": "420 Harbor Industrial Pkwy, Austin, TX 78701",
            "email": "billing@apexindustrial.example.com",
            "default_currency": "USD",
        },
        {
            "code": "VEND-NEXUS",
            "name": "Nexus Cloud & Hardware Pvt Ltd",
            "tax_id": "29AAACN9876K1Z2",
            "address": "Plot 18, Electronic City Phase 1, Bengaluru 560100",
            "email": "accounts@nexushardware.example.com",
            "default_currency": "INR",
        },
        {
            "code": "VEND-VANGUARD",
            "name": "Vanguard Precision Components",
            "tax_id": "US-EIN-84-2291044",
            "address": "880 Tech Ridge Blvd, San Jose, CA 95134",
            "email": "ar@vanguardprecision.example.com",
            "default_currency": "USD",
        },
        {
            "code": "VEND-MERIDIAN",
            "name": "Meridian Office Logistics",
            "tax_id": "GB-VAT-551029384",
            "address": "14 Bishopsgate, London EC2N 4BQ",
            "email": "finance@meridianlogistics.example.com",
            "default_currency": "USD",
        },
    ]

    vendor_map = {}
    for v_data in vendors_data:
        existing = db.query(Vendor).filter(Vendor.code == v_data["code"]).first()
        if not existing:
            existing = Vendor(**v_data)
            db.add(existing)
            db.flush()
        vendor_map[v_data["code"]] = existing

    pos_data = [
        {
            "po_number": "PO-2026-1001",
            "vendor_code": "VEND-APEX",
            "po_date": "2026-11-10",
            "currency": "USD",
            "tax_rate": Decimal("0.0800"),
            "discount_amount": Decimal("0.0000"),
            "expected_subtotal": Decimal("2775.0000"),
            "expected_tax": Decimal("222.0000"),
            "expected_total": Decimal("2997.0000"),
            "status": "OPEN",
            "notes": "Q4 plant maintenance hydraulic & valve replenishment",
            "items": [
                {
                    "sku": "SKU-IND-101",
                    "description": "Industrial Hydraulic Valve 2-Inch",
                    "ordered_quantity": Decimal("10.0000"),
                    "unit_price": Decimal("125.0000"),
                    "tax_rate": Decimal("0.0800"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("1250.0000"),
                },
                {
                    "sku": "SKU-IND-204",
                    "description": "Stainless Steel Pressure Gauge",
                    "ordered_quantity": Decimal("25.0000"),
                    "unit_price": Decimal("32.0000"),
                    "tax_rate": Decimal("0.0800"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("800.0000"),
                },
                {
                    "sku": "SKU-IND-309",
                    "description": "High-Temp Silicone Gasket Kit",
                    "ordered_quantity": Decimal("50.0000"),
                    "unit_price": Decimal("14.5000"),
                    "tax_rate": Decimal("0.0800"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("725.0000"),
                },
            ],
        },
        {
            "po_number": "PO-2026-1002",
            "vendor_code": "VEND-APEX",
            "po_date": "2026-11-12",
            "currency": "USD",
            "tax_rate": Decimal("0.0800"),
            "discount_amount": Decimal("100.0000"),
            "expected_subtotal": Decimal("3200.0000"),
            "expected_tax": Decimal("248.0000"),
            "expected_total": Decimal("3348.0000"),
            "status": "OPEN",
            "notes": "Assembly line pneumatic actuator upgrade (includes $100 contract rebate)",
            "items": [
                {
                    "sku": "SKU-IND-450",
                    "description": "Heavy Duty Pneumatic Actuator",
                    "ordered_quantity": Decimal("4.0000"),
                    "unit_price": Decimal("450.0000"),
                    "tax_rate": Decimal("0.0800"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("1800.0000"),
                },
                {
                    "sku": "SKU-IND-512",
                    "description": "Precision Flow Sensor Module",
                    "ordered_quantity": Decimal("8.0000"),
                    "unit_price": Decimal("175.0000"),
                    "tax_rate": Decimal("0.0800"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("1400.0000"),
                },
            ],
        },
        {
            "po_number": "PO-2026-2001",
            "vendor_code": "VEND-NEXUS",
            "po_date": "2026-11-14",
            "currency": "INR",
            "tax_rate": Decimal("0.1800"),
            "discount_amount": Decimal("0.0000"),
            "expected_subtotal": Decimal("404000.0000"),
            "expected_tax": Decimal("72720.0000"),
            "expected_total": Decimal("476720.0000"),
            "status": "OPEN",
            "notes": "Data center rack server & switch procurement (18% GST)",
            "items": [
                {
                    "sku": "SKU-IT-901",
                    "description": "Enterprise Rackmount Server 2U",
                    "ordered_quantity": Decimal("2.0000"),
                    "unit_price": Decimal("145000.0000"),
                    "tax_rate": Decimal("0.1800"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("290000.0000"),
                },
                {
                    "sku": "SKU-IT-905",
                    "description": "10GbE Managed SFP+ Switch",
                    "ordered_quantity": Decimal("3.0000"),
                    "unit_price": Decimal("38000.0000"),
                    "tax_rate": Decimal("0.1800"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("114000.0000"),
                },
            ],
        },
        {
            "po_number": "PO-2026-3001",
            "vendor_code": "VEND-VANGUARD",
            "po_date": "2026-11-15",
            "currency": "USD",
            "tax_rate": Decimal("0.0750"),
            "discount_amount": Decimal("50.0000"),
            "expected_subtotal": Decimal("2220.0000"),
            "expected_tax": Decimal("162.7500"),
            "expected_total": Decimal("2332.7500"),
            "status": "OPEN",
            "notes": "Prototype enclosure hardware batch",
            "items": [
                {
                    "sku": "SKU-VPC-01",
                    "description": "CNC Machined Aluminum Chassis",
                    "ordered_quantity": Decimal("15.0000"),
                    "unit_price": Decimal("88.0000"),
                    "tax_rate": Decimal("0.0750"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("1320.0000"),
                },
                {
                    "sku": "SKU-VPC-08",
                    "description": "Anodized Thermal Heat Sink",
                    "ordered_quantity": Decimal("40.0000"),
                    "unit_price": Decimal("22.5000"),
                    "tax_rate": Decimal("0.0750"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("900.0000"),
                },
            ],
        },
        {
            "po_number": "PO-2026-4001",
            "vendor_code": "VEND-MERIDIAN",
            "po_date": "2026-11-18",
            "currency": "USD",
            "tax_rate": Decimal("0.1000"),
            "discount_amount": Decimal("0.0000"),
            "expected_subtotal": Decimal("4860.0000"),
            "expected_tax": Decimal("486.0000"),
            "expected_total": Decimal("5346.0000"),
            "status": "OPEN",
            "notes": "Engineering floor seating Phase A",
            "items": [
                {
                    "sku": "SKU-MOL-11",
                    "description": "Ergonomic Mesh Task Chair",
                    "ordered_quantity": Decimal("12.0000"),
                    "unit_price": Decimal("310.0000"),
                    "tax_rate": Decimal("0.1000"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("3720.0000"),
                },
                {
                    "sku": "SKU-MOL-22",
                    "description": "Dual-Monitor Articulating Arm",
                    "ordered_quantity": Decimal("12.0000"),
                    "unit_price": Decimal("95.0000"),
                    "tax_rate": Decimal("0.1000"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("1140.0000"),
                },
            ],
        },
        {
            "po_number": "PO-2026-4002",
            "vendor_code": "VEND-MERIDIAN",
            "po_date": "2026-11-19",
            "currency": "USD",
            "tax_rate": Decimal("0.1000"),
            "discount_amount": Decimal("0.0000"),
            "expected_subtotal": Decimal("2430.0000"),
            "expected_tax": Decimal("243.0000"),
            "expected_total": Decimal("2673.0000"),
            "status": "OPEN",
            "notes": "Engineering floor seating Phase B",
            "items": [
                {
                    "sku": "SKU-MOL-11",
                    "description": "Ergonomic Mesh Task Chair",
                    "ordered_quantity": Decimal("6.0000"),
                    "unit_price": Decimal("310.0000"),
                    "tax_rate": Decimal("0.1000"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("1860.0000"),
                },
                {
                    "sku": "SKU-MOL-22",
                    "description": "Dual-Monitor Articulating Arm",
                    "ordered_quantity": Decimal("6.0000"),
                    "unit_price": Decimal("95.0000"),
                    "tax_rate": Decimal("0.1000"),
                    "discount_amount": Decimal("0.0000"),
                    "line_total": Decimal("570.0000"),
                },
            ],
        },
    ]

    for po_entry in pos_data:
        vendor = vendor_map[po_entry["vendor_code"]]
        po = PurchaseOrder(
            po_number=po_entry["po_number"],
            vendor_id=vendor.id,
            po_date=po_entry["po_date"],
            currency=po_entry["currency"],
            tax_rate=po_entry["tax_rate"],
            discount_amount=po_entry["discount_amount"],
            expected_subtotal=po_entry["expected_subtotal"],
            expected_tax=po_entry["expected_tax"],
            expected_total=po_entry["expected_total"],
            status=po_entry["status"],
            notes=po_entry["notes"],
        )
        db.add(po)
        db.flush()

        for item in po_entry["items"]:
            db.add(PurchaseOrderItem(purchase_order_id=po.id, **item))

    db.commit()
