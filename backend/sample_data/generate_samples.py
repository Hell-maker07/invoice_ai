from pathlib import Path
from typing import Any, Dict

from sample_data.invoice_doc_builder import render_invoice_pdf, render_scanned_pdf_or_image


SAMPLE_DIR = Path(__file__).resolve().parent


DEMO_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "clean": {
        "key": "clean",
        "title": "Clean Invoice — Exact PO Match",
        "expected_decision": "VERIFIED",
        "description": "Apex Industrial Supplies invoice matching PO-2026-1001 across all 3 line items, unit prices, 8% tax, and $2,997.00 total.",
        "filename": "demo_clean_verified.pdf",
        "spec": {
            "invoice_number": "INV-2026-8801",
            "invoice_date": "2026-11-20",
            "due_date": "2026-12-20",
            "po_number": "PO-2026-1001",
            "currency": "USD",
            "vendor_name": "Apex Industrial Supplies Ltd.",
            "vendor_address": "420 Harbor Industrial Pkwy, Austin, TX 78701",
            "vendor_tax_id": "27AABCA1234F1Z5",
            "items": [
                {
                    "sku": "SKU-IND-101",
                    "description": "Industrial Hydraulic Valve 2-Inch",
                    "quantity": "10",
                    "unit_price": "125.00",
                    "tax_rate_pct": "8.0",
                    "line_total": "1250.00",
                },
                {
                    "sku": "SKU-IND-204",
                    "description": "Stainless Steel Pressure Gauge",
                    "quantity": "25",
                    "unit_price": "32.00",
                    "tax_rate_pct": "8.0",
                    "line_total": "800.00",
                },
                {
                    "sku": "SKU-IND-309",
                    "description": "High-Temp Silicone Gasket Kit",
                    "quantity": "50",
                    "unit_price": "14.50",
                    "tax_rate_pct": "8.0",
                    "line_total": "725.00",
                },
            ],
            "subtotal": "2775.00",
            "discount": "0.00",
            "tax_amount": "222.00",
            "final_amount": "2997.00",
        },
    },
    "discrepant": {
        "key": "discrepant",
        "title": "Discrepant Invoice — Quantity & Unit Price Overbilling",
        "expected_decision": "DISCREPANCY DETECTED",
        "description": "Vanguard Precision Components invoice referencing PO-2026-3001 bills 18 Aluminum Chassis instead of 15 ordered and charges $96.00 instead of $88.00.",
        "filename": "demo_discrepancy_detected.pdf",
        "spec": {
            "invoice_number": "INV-2026-9042",
            "invoice_date": "2026-11-21",
            "due_date": "2026-12-21",
            "po_number": "PO-2026-3001",
            "currency": "USD",
            "vendor_name": "Vanguard Precision Components",
            "vendor_address": "880 Tech Ridge Blvd, San Jose, CA 95134",
            "vendor_tax_id": "US-EIN-84-2291044",
            "items": [
                {
                    "sku": "SKU-VPC-01",
                    "description": "CNC Machined Aluminum Chassis",
                    "quantity": "18",
                    "unit_price": "96.00",
                    "tax_rate_pct": "7.5",
                    "line_total": "1728.00",
                },
                {
                    "sku": "SKU-VPC-08",
                    "description": "Anodized Thermal Heat Sink",
                    "quantity": "40",
                    "unit_price": "22.50",
                    "tax_rate_pct": "7.5",
                    "line_total": "900.00",
                },
            ],
            "subtotal": "2628.00",
            "discount": "50.00",
            "tax_amount": "193.35",
            "final_amount": "2771.35",
        },
    },
    "uncertain": {
        "key": "uncertain",
        "title": "Uncertain Invoice — Missing PO Reference & Ambiguous Match",
        "expected_decision": "REVIEW REQUIRED",
        "description": "Meridian Office Logistics invoice omits the PO reference while two active Meridian POs exist in the database, triggering ambiguity & human review guardrails.",
        "filename": "demo_uncertain_review.pdf",
        "spec": {
            "invoice_number": "INV-2026-7710",
            "invoice_date": "2026-11-22",
            "due_date": "2026-12-22",
            "po_number": None,
            "currency": "USD",
            "vendor_name": "Meridian Office Logistics",
            "vendor_address": "14 Bishopsgate, London EC2N 4BQ",
            "vendor_tax_id": "GB-VAT-551029384",
            "items": [
                {
                    "sku": "SKU-MOL-11",
                    "description": "Ergonomic Mesh Task Chair",
                    "quantity": "12",
                    "unit_price": "310.00",
                    "tax_rate_pct": "10.0",
                    "line_total": "3720.00",
                },
                {
                    "sku": "SKU-MOL-22",
                    "description": "Dual-Monitor Articulating Arm",
                    "quantity": "12",
                    "unit_price": "95.00",
                    "tax_rate_pct": "10.0",
                    "line_total": "1140.00",
                },
            ],
            "subtotal": "4860.00",
            "discount": "0.00",
            "tax_amount": "486.00",
            "final_amount": "5346.00",
        },
    },
}


def generate_all_demo_pdfs() -> None:
    for scenario in DEMO_SCENARIOS.values():
        render_invoice_pdf(SAMPLE_DIR / scenario["filename"], scenario["spec"])


if __name__ == "__main__":
    generate_all_demo_pdfs()
    print("Generated demo PDFs in", SAMPLE_DIR)
