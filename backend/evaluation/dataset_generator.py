import json
from pathlib import Path
from typing import Any, Dict, List

from sample_data.invoice_doc_builder import render_invoice_pdf, render_scanned_pdf_or_image

DATASET_DIR = Path(__file__).resolve().parent / "dataset"


def _base_apex_1001() -> Dict[str, Any]:
    return {
        "invoice_number": "INV-EVAL-001",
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
    }


def generate_evaluation_dataset(dataset_dir: Path = DATASET_DIR) -> List[Dict[str, Any]]:
    """Generate 24 labelled test cases covering normal, discrepancy, edge, and failure scenarios."""
    dataset_dir.mkdir(parents=True, exist_ok=True)
    cases: List[Dict[str, Any]] = []

    def add_pdf_case(
        cid: str,
        scenario: str,
        spec: Dict[str, Any],
        expected_decision: str,
        expected_discrepancy_types: List[str],
        mode: str = "pdf",
    ):
        ext = "png" if mode in {"png_low", "png_clean"} else "pdf"
        file_path = dataset_dir / f"{cid}.{ext}"
        if mode == "pdf":
            render_invoice_pdf(file_path, spec)
        elif mode == "scanned_low":
            render_scanned_pdf_or_image(file_path, spec, as_png=False, blur_radius=1.8, low_contrast=True)
        elif mode == "png_low":
            render_scanned_pdf_or_image(file_path, spec, as_png=True, blur_radius=2.1, low_contrast=True)
        elif mode == "png_clean":
            render_scanned_pdf_or_image(file_path, spec, as_png=True, blur_radius=0.0, low_contrast=False)

        gt = {
            "invoice_number": spec.get("invoice_number"),
            "invoice_date": spec.get("invoice_date"),
            "vendor_name": spec.get("vendor_name"),
            "po_number": spec.get("po_number"),
            "currency": spec.get("currency"),
            "subtotal": spec.get("subtotal"),
            "tax_amount": spec.get("tax_amount"),
            "final_amount": spec.get("final_amount"),
        }
        cases.append(
            {
                "case_id": cid,
                "scenario": scenario,
                "file_path": str(file_path),
                "expected_decision": expected_decision,
                "expected_discrepancy_types": expected_discrepancy_types,
                "ground_truth": gt,
                "readable": mode not in {"scanned_low", "png_low"},
            }
        )

    # 01: Clean invoice with exact PO match
    s01 = _base_apex_1001()
    add_pdf_case("EVAL-01", "Clean invoice with exact PO match", s01, "VERIFIED", [])

    # 02: Multiple line items (INR GST PO-2026-2001)
    s02 = {
        "invoice_number": "INV-EVAL-002",
        "invoice_date": "2026-11-20",
        "due_date": "2026-12-20",
        "po_number": "PO-2026-2001",
        "currency": "INR",
        "vendor_name": "Nexus Cloud & Hardware Pvt Ltd",
        "vendor_address": "Plot 18, Electronic City Phase 1, Bengaluru 560100",
        "vendor_tax_id": "29AAACN9876K1Z2",
        "items": [
            {
                "sku": "SKU-IT-901",
                "description": "Enterprise Rackmount Server 2U",
                "quantity": "2",
                "unit_price": "145000.00",
                "tax_rate_pct": "18.0",
                "line_total": "290000.00",
            },
            {
                "sku": "SKU-IT-905",
                "description": "10GbE Managed SFP+ Switch",
                "quantity": "3",
                "unit_price": "38000.00",
                "tax_rate_pct": "18.0",
                "line_total": "114000.00",
            },
        ],
        "subtotal": "404000.00",
        "discount": "0.00",
        "cgst": "36360.00",
        "sgst": "36360.00",
        "tax_amount": "72720.00",
        "final_amount": "476720.00",
    }
    add_pdf_case("EVAL-02", "Multiple line items (GST INR)", s02, "VERIFIED", [])

    # 03: Quantity mismatch
    s03 = _base_apex_1001()
    s03["invoice_number"] = "INV-EVAL-003"
    s03["items"][0]["quantity"] = "14"
    s03["items"][0]["line_total"] = "1750.00"
    s03["subtotal"] = "3275.00"
    s03["tax_amount"] = "262.00"
    s03["final_amount"] = "3537.00"
    add_pdf_case("EVAL-03", "Quantity mismatch", s03, "DISCREPANCY DETECTED", ["QUANTITY_MISMATCH"])

    # 04: Unit price mismatch
    s04 = _base_apex_1001()
    s04["invoice_number"] = "INV-EVAL-004"
    s04["items"][1]["unit_price"] = "40.00"
    s04["items"][1]["line_total"] = "1000.00"
    s04["subtotal"] = "2975.00"
    s04["tax_amount"] = "238.00"
    s04["final_amount"] = "3213.00"
    add_pdf_case("EVAL-04", "Unit price mismatch", s04, "DISCREPANCY DETECTED", ["UNIT_PRICE_MISMATCH"])

    # 05: Incorrect subtotal
    s05 = _base_apex_1001()
    s05["invoice_number"] = "INV-EVAL-005"
    s05["subtotal"] = "2875.00"
    add_pdf_case("EVAL-05", "Incorrect subtotal", s05, "DISCREPANCY DETECTED", ["SUBTOTAL_MISMATCH"])

    # 06: Incorrect tax
    s06 = _base_apex_1001()
    s06["invoice_number"] = "INV-EVAL-006"
    s06["tax_amount"] = "300.00"
    s06["final_amount"] = "3075.00"
    add_pdf_case("EVAL-06", "Incorrect tax", s06, "DISCREPANCY DETECTED", ["TAX_MISMATCH"])

    # 07: Incorrect final amount
    s07 = _base_apex_1001()
    s07["invoice_number"] = "INV-EVAL-007"
    s07["final_amount"] = "3150.00"
    add_pdf_case("EVAL-07", "Incorrect final amount", s07, "DISCREPANCY DETECTED", ["FINAL_AMOUNT_MISMATCH"])

    # 08: Missing invoice number
    s08 = _base_apex_1001()
    s08["invoice_number"] = None
    add_pdf_case("EVAL-08", "Missing invoice number", s08, "REVIEW REQUIRED", [])

    # 09: Missing vendor
    s09 = _base_apex_1001()
    s09["invoice_number"] = "INV-EVAL-009"
    s09["vendor_name"] = None
    add_pdf_case("EVAL-09", "Missing vendor", s09, "REVIEW REQUIRED", [])

    # 10: Missing PO reference
    s10 = _base_apex_1001()
    s10["invoice_number"] = "INV-EVAL-010"
    s10["po_number"] = None
    add_pdf_case("EVAL-10", "Missing PO reference", s10, "REVIEW REQUIRED", [])

    # 11: Poor-quality scanned invoice (PDF)
    s11 = _base_apex_1001()
    s11["invoice_number"] = "INV-EVAL-011"
    add_pdf_case("EVAL-11", "Poor-quality scanned invoice", s11, "REVIEW REQUIRED", [], mode="scanned_low")

    # 12: Low-confidence extraction (degraded PNG scan)
    s12 = _base_apex_1001()
    s12["invoice_number"] = "INV-EVAL-012"
    add_pdf_case("EVAL-12", "Low-confidence extraction (PNG)", s12, "REVIEW REQUIRED", [], mode="png_low")

    # 13: Unmatched purchase order
    s13 = _base_apex_1001()
    s13["invoice_number"] = "INV-EVAL-013"
    s13["po_number"] = "PO-2026-9999"
    add_pdf_case("EVAL-13", "Unmatched purchase order", s13, "REVIEW REQUIRED", [])

    # 14: Ambiguous purchase order (Meridian has PO-2026-4001 & PO-2026-4002, no PO ref)
    s14 = {
        "invoice_number": "INV-EVAL-014",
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
    }
    add_pdf_case("EVAL-14", "Ambiguous purchase order", s14, "REVIEW REQUIRED", [])

    # 15: Incorrect vendor
    s15 = _base_apex_1001()
    s15["invoice_number"] = "INV-EVAL-015"
    s15["vendor_name"] = "Omega Unregistered Traders LLC"
    add_pdf_case("EVAL-15", "Incorrect vendor", s15, "DISCREPANCY DETECTED", ["VENDOR_MISMATCH"])

    # 16: Duplicate invoice (re-uses EVAL-01 invoice_number + vendor)
    s16 = _base_apex_1001()
    s16["invoice_number"] = "INV-EVAL-001"
    add_pdf_case("EVAL-16", "Duplicate invoice", s16, "DISCREPANCY DETECTED", ["DUPLICATE_INVOICE"])

    # 17: Invalid quantity (negative)
    s17 = _base_apex_1001()
    s17["invoice_number"] = "INV-EVAL-017"
    s17["items"][0]["quantity"] = "-5"
    add_pdf_case("EVAL-17", "Invalid quantity", s17, "DISCREPANCY DETECTED", ["INVALID_QUANTITY"])

    # 18: Negative or invalid unit price
    s18 = _base_apex_1001()
    s18["invoice_number"] = "INV-EVAL-018"
    s18["items"][0]["unit_price"] = "-125.00"
    add_pdf_case("EVAL-18", "Negative unit price", s18, "DISCREPANCY DETECTED", ["INVALID_UNIT_PRICE"])

    # 19: Currency mismatch
    s19 = _base_apex_1001()
    s19["invoice_number"] = "INV-EVAL-019"
    s19["currency"] = "EUR"
    add_pdf_case("EVAL-19", "Currency mismatch", s19, "DISCREPANCY DETECTED", ["CURRENCY_MISMATCH"])

    # 20: Incorrect discount (PO-2026-1002 expects $100 discount, invoice shows $0)
    s20 = {
        "invoice_number": "INV-EVAL-020",
        "invoice_date": "2026-11-22",
        "due_date": "2026-12-22",
        "po_number": "PO-2026-1002",
        "currency": "USD",
        "vendor_name": "Apex Industrial Supplies Ltd.",
        "vendor_address": "420 Harbor Industrial Pkwy, Austin, TX 78701",
        "vendor_tax_id": "27AABCA1234F1Z5",
        "items": [
            {
                "sku": "SKU-IND-450",
                "description": "Heavy Duty Pneumatic Actuator",
                "quantity": "4",
                "unit_price": "450.00",
                "tax_rate_pct": "8.0",
                "line_total": "1800.00",
            },
            {
                "sku": "SKU-IND-512",
                "description": "Precision Flow Sensor Module",
                "quantity": "8",
                "unit_price": "175.00",
                "tax_rate_pct": "8.0",
                "line_total": "1400.00",
            },
        ],
        "subtotal": "3200.00",
        "discount": "0.00",
        "tax_amount": "256.00",
        "final_amount": "3456.00",
    }
    add_pdf_case("EVAL-20", "Incorrect discount", s20, "DISCREPANCY DETECTED", ["DISCOUNT_MISMATCH"])

    # 21: Rounding boundary case (PO-2026-3001 expected tax 162.75, total 2332.75; invoice has 0.02 rounding diff <= 0.05 tolerance)
    s21 = {
        "invoice_number": "INV-EVAL-021",
        "invoice_date": "2026-11-23",
        "due_date": "2026-12-23",
        "po_number": "PO-2026-3001",
        "currency": "USD",
        "vendor_name": "Vanguard Precision Components",
        "vendor_address": "880 Tech Ridge Blvd, San Jose, CA 95134",
        "vendor_tax_id": "US-EIN-84-2291044",
        "items": [
            {
                "sku": "SKU-VPC-01",
                "description": "CNC Machined Aluminum Chassis",
                "quantity": "15",
                "unit_price": "88.00",
                "tax_rate_pct": "7.5",
                "line_total": "1320.00",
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
        "subtotal": "2220.00",
        "discount": "50.00",
        "tax_amount": "162.77",
        "final_amount": "2332.77",
    }
    add_pdf_case("EVAL-21", "Rounding boundary case (within tolerance)", s21, "VERIFIED", [])

    # 22: Unexpected line item
    s22 = _base_apex_1001()
    s22["invoice_number"] = "INV-EVAL-022"
    s22["items"].append(
        {
            "sku": "SKU-EXT-999",
            "description": "Unordered Express Freight Surcharge",
            "quantity": "1",
            "unit_price": "250.00",
            "tax_rate_pct": "8.0",
            "line_total": "250.00",
        }
    )
    s22["subtotal"] = "3025.00"
    s22["tax_amount"] = "242.00"
    s22["final_amount"] = "3267.00"
    add_pdf_case("EVAL-22", "Unexpected line item", s22, "DISCREPANCY DETECTED", ["UNEXPECTED_LINE_ITEM"])

    # 23: Missing line item
    s23 = _base_apex_1001()
    s23["invoice_number"] = "INV-EVAL-023"
    s23["items"] = s23["items"][:2]
    s23["subtotal"] = "2050.00"
    s23["tax_amount"] = "164.00"
    s23["final_amount"] = "2214.00"
    add_pdf_case("EVAL-23", "Missing line item", s23, "DISCREPANCY DETECTED", ["MISSING_LINE_ITEM"])

    # 24: Corrupt or unreadable document
    corrupt_path = dataset_dir / "EVAL-24.pdf"
    corrupt_path.write_bytes(b"%PDF-1.4\n%%CORRUPTED_BINARY_OBJECT_STREAM_EOF_MISSING")
    cases.append(
        {
            "case_id": "EVAL-24",
            "scenario": "Corrupt or unreadable document",
            "file_path": str(corrupt_path),
            "expected_decision": "REVIEW REQUIRED",
            "expected_discrepancy_types": [],
            "ground_truth": {},
            "readable": False,
        }
    )

    manifest_path = dataset_dir / "ground_truth.json"
    manifest = [{**case, "file_path": Path(case["file_path"]).name} for case in cases]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return cases


if __name__ == "__main__":
    generated = generate_evaluation_dataset()
    print(f"Generated {len(generated)} evaluation test cases in {DATASET_DIR}")
