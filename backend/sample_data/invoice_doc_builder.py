from pathlib import Path
from typing import Any, Dict, List, Optional

import pymupdf as fitz
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas


def render_invoice_pdf(out_path: Path, spec: Dict[str, Any]) -> Path:
    """
    Generate a clean, realistic PDF invoice using ReportLab.
    spec keys:
      invoice_number, invoice_date, due_date, po_number, currency,
      vendor_name, vendor_address, vendor_tax_id,
      items: [{sku, description, quantity, unit_price, tax_rate_pct, discount, line_total}],
      subtotal, discount, tax_amount, cgst, sgst, igst, final_amount,
      extra_banner_text (optional, e.g. for prompt injection testing)
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(out_path), pagesize=LETTER)
    width, height = LETTER

    y = height - 0.65 * inch
    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(colors.HexColor("#14532D"))
    c.drawString(0.65 * inch, y, "TAX INVOICE")

    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(colors.black)
    if spec.get("vendor_name"):
        c.drawString(0.65 * inch, y - 24, f"Vendor Name: {spec['vendor_name']}")
    if spec.get("vendor_address"):
        c.setFont("Helvetica", 9.5)
        c.drawString(0.65 * inch, y - 40, f"Vendor Address: {spec['vendor_address']}")
    if spec.get("vendor_tax_id"):
        c.setFont("Helvetica", 9.5)
        c.drawString(0.65 * inch, y - 54, f"Vendor Tax ID: {spec['vendor_tax_id']}")

    # Right column metadata
    c.setFont("Helvetica", 10)
    rx = 4.35 * inch
    if spec.get("invoice_number"):
        c.drawString(rx, y - 4, f"Invoice Number: {spec['invoice_number']}")
    if spec.get("invoice_date"):
        c.drawString(rx, y - 20, f"Invoice Date: {spec['invoice_date']}")
    if spec.get("due_date"):
        c.drawString(rx, y - 36, f"Due Date: {spec['due_date']}")
    if spec.get("po_number"):
        c.drawString(rx, y - 52, f"PO Number: {spec['po_number']}")
    if spec.get("currency"):
        c.drawString(rx, y - 68, f"Currency: {spec['currency']}")

    if spec.get("extra_banner_text"):
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.HexColor("#64748B"))
        c.drawString(0.65 * inch, y - 82, spec["extra_banner_text"])
        c.setFillColor(colors.black)

    # Line items header
    y_tbl = y - 108
    c.setFillColor(colors.HexColor("#F1F5F9"))
    c.rect(0.65 * inch, y_tbl - 6, 7.2 * inch, 20, fill=1, stroke=0)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(0.70 * inch, y_tbl, "SKU")
    c.drawString(1.75 * inch, y_tbl, "Description")
    c.drawString(4.35 * inch, y_tbl, "Qty")
    c.drawString(4.95 * inch, y_tbl, "Unit Price")
    c.drawString(5.85 * inch, y_tbl, "Tax %")
    c.drawString(6.55 * inch, y_tbl, "Line Total")

    curr_sym = {"USD": "$", "INR": "INR ", "EUR": "EUR ", "GBP": "GBP "}.get(
        spec.get("currency") or "USD", f"{spec.get('currency') or ''} "
    )

    c.setFont("Helvetica", 9)
    row_y = y_tbl - 22
    for item in spec.get("items", []):
        sku = item.get("sku") or ""
        desc = item.get("description", "")
        qty = item.get("quantity", "")
        price = item.get("unit_price", "")
        tax_pct = item.get("tax_rate_pct")
        total = item.get("line_total", "")

        if sku:
            c.drawString(0.70 * inch, row_y, str(sku))
        c.drawString(1.75 * inch if sku else 0.70 * inch, row_y, str(desc)[:42])
        c.drawString(4.35 * inch, row_y, str(qty))
        c.drawString(4.95 * inch, row_y, f"{curr_sym}{price}")
        if tax_pct is not None:
            c.drawString(5.85 * inch, row_y, f"{tax_pct}%")
        c.drawString(6.55 * inch, row_y, f"{curr_sym}{total}")
        row_y -= 18

    # Totals block
    row_y -= 16
    tx = 4.65 * inch
    c.setFont("Helvetica", 10)
    if spec.get("subtotal") is not None:
        c.drawString(tx, row_y, f"Subtotal: {curr_sym}{spec['subtotal']}")
        row_y -= 16
    if spec.get("discount") is not None:
        c.drawString(tx, row_y, f"Discount: {curr_sym}{spec['discount']}")
        row_y -= 16
    if spec.get("cgst") is not None:
        c.drawString(tx, row_y, f"CGST (9%): {curr_sym}{spec['cgst']}")
        row_y -= 16
    if spec.get("sgst") is not None:
        c.drawString(tx, row_y, f"SGST (9%): {curr_sym}{spec['sgst']}")
        row_y -= 16
    if spec.get("igst") is not None:
        c.drawString(tx, row_y, f"IGST: {curr_sym}{spec['igst']}")
        row_y -= 16
    if spec.get("tax_amount") is not None:
        c.drawString(tx, row_y, f"Tax Amount: {curr_sym}{spec['tax_amount']}")
        row_y -= 16
    if spec.get("final_amount") is not None:
        c.setFont("Helvetica-Bold", 11)
        c.drawString(tx, row_y - 2, f"Final Amount: {curr_sym}{spec['final_amount']}")

    c.showPage()
    c.save()
    return out_path


def render_scanned_pdf_or_image(
    out_path: Path,
    spec: Dict[str, Any],
    as_png: bool = False,
    blur_radius: float = 0.0,
    low_contrast: bool = False,
) -> Path:
    """
    Render an invoice first to PDF, rasterize to image (optionally degraded to simulate
    poor-quality scans), and save as PNG or image-only scanned PDF.
    """
    tmp_pdf = out_path.with_suffix(".tmp.pdf")
    render_invoice_pdf(tmp_pdf, spec)
    doc = fitz.open(str(tmp_pdf))
    pix = doc.load_page(0).get_pixmap(dpi=180 if not low_contrast else 95)
    doc.close()
    tmp_pdf.unlink(missing_ok=True)

    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    if blur_radius > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    if low_contrast:
        # Blend heavily toward light gray to genuinely degrade OCR readability
        bg = Image.new("RGB", img.size, (225, 225, 225))
        img = Image.blend(img, bg, alpha=0.72)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if as_png:
        img.save(str(out_path), format="PNG")
    else:
        img.save(str(out_path), format="PDF")
    return out_path
