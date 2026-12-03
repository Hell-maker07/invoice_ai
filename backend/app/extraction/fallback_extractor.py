import re
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Tuple

from app.extraction.pdf_ocr import DocumentTextResult
from app.schemas.extraction import (
    ExtractedInvoiceSchema,
    ExtractedLineItem,
    FieldProvenance,
)


def _clean_number(raw: Optional[str]) -> Optional[Decimal]:
    if not raw:
        return None
    s = raw.strip()
    # Handle parentheses negative like (125.00)
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1]
    s = re.sub(r"[^\d.\-]", "", s.replace(",", ""))
    if not s or s in {"-", ".", "-."}:
        return None
    try:
        val = Decimal(s)
        return -val if negative else val
    except InvalidOperation:
        return None


def _find_field_with_evidence(
    lines: List[str], patterns: List[str], page_num: int = 1
) -> Tuple[Optional[str], Optional[str], int]:
    for line in lines:
        for pat in patterns:
            m = re.search(pat, line, re.IGNORECASE)
            if m:
                val = m.group(1).strip()
                if val and val.lower() not in {"n/a", "none", "null", "missing", "---", "-"}:
                    return val, line.strip(), page_num
    return None, None, page_num


def _detect_currency(text: str) -> Tuple[Optional[str], Optional[str]]:
    m = re.search(r"(?:Currency|Curr\.?)\s*[:\-]\s*([A-Z]{3})\b", text, re.IGNORECASE)
    if m:
        return m.group(1).upper(), m.group(0).strip()
    for code in ("USD", "INR", "EUR", "GBP", "CAD", "AUD", "JPY", "XYZ"):
        if re.search(rf"\b{code}\b", text):
            return code, f"Currency code '{code}' detected in document"
    if "₹" in text or re.search(r"\bRs\.?\s*\d", text):
        return "INR", "Symbol ₹ / Rs. detected"
    if "€" in text:
        return "EUR", "Symbol € detected"
    if "£" in text:
        return "GBP", "Symbol £ detected"
    if "$" in text:
        return "USD", "Symbol $ detected"
    return None, None


def _parse_line_items(
    pages_text: List[Tuple[int, str]], default_tax_rate: Optional[Decimal] = None
) -> List[ExtractedLineItem]:
    items: List[ExtractedLineItem] = []

    # Pattern 1: SKU  Description  Qty  UnitPrice  [Tax%]  [Discount]  LineTotal
    # Supports optional currency symbols/codes and negative numbers for invalid-data detection
    curr_prefix = r"(?:[$₹€£]|(?:USD|INR|EUR|GBP|CAD|AUD)\s*)?"
    sku_row_re = re.compile(
        rf"^(?P<sku>[A-Z]{{2,6}}-[A-Z0-9\-]+)\s+"
        rf"(?P<desc>.+?)\s+"
        rf"(?P<qty>-?\d+(?:\.\d+)?)\s+"
        rf"(?P<price>-?{curr_prefix}-?[\d,]+(?:\.\d+)?)\s+"
        rf"(?:(?P<tax>\d+(?:\.\d+)?)\s*%\s+)?"
        rf"(?:(?P<disc>-?{curr_prefix}-?[\d,]+(?:\.\d+)?)\s+)?"
        rf"(?P<total>-?{curr_prefix}-?[\d,]+(?:\.\d+)?)$"
    )

    # Pattern 2: No SKU, numbered or plain description: Description  Qty  UnitPrice  [Tax%]  LineTotal
    plain_row_re = re.compile(
        rf"^(?:\d+[\.\)]\s+)?(?P<desc>[A-Za-z][A-Za-z0-9\s\-\/,&()]{{3,}}?)\s+"
        rf"(?P<qty>-?\d+(?:\.\d+)?)\s+"
        rf"(?P<price>-?{curr_prefix}-?[\d,]+(?:\.\d+)?)\s+"
        rf"(?:(?P<tax>\d+(?:\.\d+)?)\s*%\s+)?"
        rf"(?P<total>-?{curr_prefix}-?[\d,]+(?:\.\d+)?)$"
    )

    skip_prefixes = (
        "subtotal",
        "sub-total",
        "discount",
        "tax",
        "cgst",
        "sgst",
        "igst",
        "total",
        "grand total",
        "amount due",
        "final amount",
        "invoice",
        "purchase order",
        "po number",
        "vendor",
        "bill to",
        "ship to",
        "date",
        "due date",
        "page ",
        "sku ",
        "item ",
        "description ",
    )

    for page_num, text in pages_text:
        for raw_line in text.splitlines():
            line = " ".join(raw_line.split()).strip()
            if not line or len(line) < 8:
                continue
            low = line.lower()
            if any(low.startswith(pref) for pref in skip_prefixes):
                continue
            if "sku" in low and "qty" in low and "price" in low:
                continue

            m = sku_row_re.match(line)
            if m:
                qty = _clean_number(m.group("qty"))
                price = _clean_number(m.group("price"))
                tax_pct = _clean_number(m.group("tax"))
                disc = _clean_number(m.group("disc")) or Decimal("0.00")
                total = _clean_number(m.group("total"))
                tax_rate = (tax_pct / Decimal("100")) if tax_pct is not None else default_tax_rate
                items.append(
                    ExtractedLineItem(
                        sku=m.group("sku").strip(),
                        description=m.group("desc").strip(),
                        quantity=qty,
                        unit_price=price,
                        tax_rate=tax_rate,
                        discount=disc,
                        line_total=total,
                        confidence=0.92,
                        source_page=page_num,
                        source_evidence=line,
                    )
                )
                continue

            m2 = plain_row_re.match(line)
            if m2:
                desc = m2.group("desc").strip()
                # Avoid false positives on metadata lines like "Tax ID: 123 456 789"
                if ":" in desc:
                    continue
                qty = _clean_number(m2.group("qty"))
                price = _clean_number(m2.group("price"))
                tax_pct = _clean_number(m2.group("tax"))
                total = _clean_number(m2.group("total"))
                tax_rate = (tax_pct / Decimal("100")) if tax_pct is not None else default_tax_rate
                items.append(
                    ExtractedLineItem(
                        sku=None,
                        description=desc,
                        quantity=qty,
                        unit_price=price,
                        tax_rate=tax_rate,
                        discount=Decimal("0.00"),
                        line_total=total,
                        confidence=0.82,
                        source_page=page_num,
                        source_evidence=line,
                    )
                )

    return items


def extract_with_local_fallback(
    doc: DocumentTextResult,
    sanitized_text: str,
    prompt_injection_detected: bool,
    injection_warnings: List[str],
    is_retry: bool = False,
) -> ExtractedInvoiceSchema:
    """
    Deterministic local fallback extractor when Gemini API key is unavailable or fails.
    Clearly marks `is_fallback=True` and preserves field provenance & confidence.
    """
    lines = [ln.strip() for ln in sanitized_text.splitlines() if ln.strip()]
    provenance: Dict[str, FieldProvenance] = {}
    warnings: List[str] = list(doc.warnings) + list(injection_warnings)
    warnings.append(
        "Extracted via local deterministic fallback parser (not an LLM result)."
    )

    def record(
        field_name: str,
        val: Optional[str],
        ev: Optional[str],
        page: int = 1,
        base_conf: float = 0.94,
    ) -> Optional[str]:
        if val is None:
            provenance[field_name] = FieldProvenance(
                confidence=0.0, page_number=None, evidence=None, uncertain=True
            )
            return None
        conf = round(min(base_conf, doc.mean_ocr_confidence), 3)
        provenance[field_name] = FieldProvenance(
            confidence=conf,
            page_number=page,
            evidence=ev,
            uncertain=conf < 0.72,
        )
        return val

    inv_num, ev_inv, _ = _find_field_with_evidence(
        lines,
        [
            r"(?:Invoice\s*(?:Number|No\.?|#))\s*[:\-]\s*([A-Z0-9\-\/]+)",
            r"\bInv\s*#\s*[:\-]?\s*([A-Z0-9\-\/]+)",
        ],
    )
    record("invoice_number", inv_num, ev_inv)

    inv_date, ev_date, _ = _find_field_with_evidence(
        lines,
        [
            r"(?:Invoice\s*Date)\s*[:\-]\s*([0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{2}[\/\-][0-9]{2}[\/\-][0-9]{4}|[A-Za-z]+\s+\d{1,2},?\s+\d{4}|[^\s]+)",
        ],
    )
    record("invoice_date", inv_date, ev_date)

    due_date, ev_due, _ = _find_field_with_evidence(
        lines,
        [
            r"(?:Due\s*Date)\s*[:\-]\s*([0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{2}[\/\-][0-9]{2}[\/\-][0-9]{4}|[A-Za-z]+\s+\d{1,2},?\s+\d{4}|[^\s]+)",
        ],
    )
    record("due_date", due_date, ev_due)

    po_num, ev_po, _ = _find_field_with_evidence(
        lines,
        [
            r"(?:Purchase\s*Order(?:\s*(?:Number|No\.?|#))?|PO\s*(?:Number|No\.?|Ref|#))\s*[:\-]\s*([A-Z0-9\-]+)",
        ],
    )
    record("po_number", po_num, ev_po)

    vendor_name, ev_vendor, _ = _find_field_with_evidence(
        lines,
        [
            r"(?:Vendor(?:\s*Name)?|From|Supplier|Billed\s*By)\s*[:\-]\s*(.+?)(?=\s+(?:Invoice\s*(?:Number|No|Date)|Due\s*Date|PO\s*(?:Number|No|Ref)|Currency)\s*[:\-]|$)",
        ],
    )
    record("vendor_name", vendor_name, ev_vendor)

    vendor_addr, ev_addr, _ = _find_field_with_evidence(
        lines,
        [
            r"(?:Vendor\s*Address|Address)\s*[:\-]\s*(.+?)(?=\s+(?:Invoice\s*(?:Number|No|Date)|Due\s*Date|PO\s*(?:Number|No|Ref)|Currency)\s*[:\-]|$)",
        ],
    )
    record("vendor_address", vendor_addr, ev_addr)

    vendor_tax_id, ev_tid, _ = _find_field_with_evidence(
        lines,
        [
            r"(?:Vendor\s*(?:Tax|GST|VAT)\s*ID|GSTIN|Tax\s*ID|EIN)\s*[:\-]\s*([A-Z0-9\-]+)",
        ],
    )
    record("vendor_tax_id", vendor_tax_id, ev_tid)

    currency, ev_curr = _detect_currency(sanitized_text)
    record("currency", currency, ev_curr, base_conf=0.92)

    # Financial summaries
    money_prefix = r"(?:[$₹€£]|(?:USD|INR|EUR|GBP|CAD|AUD))?\s*"
    sub_str, ev_sub, _ = _find_field_with_evidence(
        lines, [rf"(?:Sub[\-\s]?total)\s*[:\-]?\s*{money_prefix}(-?[\d,]+(?:\.\d+)?)"]
    )
    subtotal = _clean_number(record("subtotal", sub_str, ev_sub))

    disc_str, ev_disc, _ = _find_field_with_evidence(
        lines, [rf"(?:Discount|Rebate)\s*[:\-]?\s*[-]?\s*{money_prefix}(-?[\d,]+(?:\.\d+)?)"]
    )
    discount = _clean_number(record("discount", disc_str, ev_disc))

    cgst_str, ev_cgst, _ = _find_field_with_evidence(
        lines, [rf"CGST(?:\s*\([^)]+\))?\s*[:\-]?\s*{money_prefix}(-?[\d,]+(?:\.\d+)?)"]
    )
    cgst = _clean_number(record("cgst", cgst_str, ev_cgst))

    sgst_str, ev_sgst, _ = _find_field_with_evidence(
        lines, [rf"SGST(?:\s*\([^)]+\))?\s*[:\-]?\s*{money_prefix}(-?[\d,]+(?:\.\d+)?)"]
    )
    sgst = _clean_number(record("sgst", sgst_str, ev_sgst))

    igst_str, ev_igst, _ = _find_field_with_evidence(
        lines, [rf"IGST(?:\s*\([^)]+\))?\s*[:\-]?\s*{money_prefix}(-?[\d,]+(?:\.\d+)?)"]
    )
    igst = _clean_number(record("igst", igst_str, ev_igst))

    tax_str, ev_tax, _ = _find_field_with_evidence(
        lines,
        [
            rf"(?:Total\s*Tax|Tax\s*Amount|GST\s*Amount|Tax\s*\([^)]+\)|Tax)\s*[:\-]?\s*{money_prefix}(-?[\d,]+(?:\.\d+)?)",
        ],
    )
    tax_amount = _clean_number(record("tax_amount", tax_str, ev_tax))
    if tax_amount is None and (cgst is not None or sgst is not None or igst is not None):
        tax_amount = (cgst or Decimal("0")) + (sgst or Decimal("0")) + (igst or Decimal("0"))
        provenance["tax_amount"] = FieldProvenance(
            confidence=round(min(0.9, doc.mean_ocr_confidence), 3),
            page_number=1,
            evidence="Derived from CGST/SGST/IGST components",
            uncertain=False,
        )

    final_str, ev_final, _ = _find_field_with_evidence(
        lines,
        [
            rf"(?:Final\s*(?:Invoice\s*)?Amount|Grand\s*Total|Total\s*Payable|Amount\s*Due|Total\s*Due|Invoice\s*Total)\s*[:\-]?\s*{money_prefix}(-?[\d,]+(?:\.\d+)?)",
        ],
    )
    final_amount = _clean_number(record("final_amount", final_str, ev_final))

    pages_for_items = [(p.page_number, p.text) for p in doc.pages]
    line_items = _parse_line_items(pages_for_items)
    for item in line_items:
        item.confidence = round(min(item.confidence, doc.mean_ocr_confidence), 3)

    if not line_items:
        warnings.append("No structured line items could be reliably parsed from document.")

    # Compute overall confidence from OCR quality & core field coverage
    core_fields = [
        inv_num,
        inv_date,
        vendor_name,
        po_num,
        currency,
        subtotal,
        final_amount,
    ]
    present_ratio = sum(1 for f in core_fields if f is not None) / len(core_fields)
    items_bonus = 1.0 if line_items else 0.45
    overall_conf = round(
        max(0.0, min(1.0, doc.mean_ocr_confidence * (0.55 + 0.35 * present_ratio) * items_bonus)),
        3,
    )
    if doc.is_scanned and doc.mean_ocr_confidence < 0.72:
        overall_conf = min(overall_conf, doc.mean_ocr_confidence)

    method_name = "ocr_fallback" if doc.is_scanned else "local_fallback_parser"
    if is_retry:
        warnings.append("Fallback extraction executed in retry mode (alternative OCR/parsing pass).")

    return ExtractedInvoiceSchema(
        invoice_number=inv_num,
        invoice_date=inv_date,
        due_date=due_date,
        vendor_name=vendor_name,
        vendor_address=vendor_addr,
        vendor_tax_id=vendor_tax_id,
        po_number=po_num,
        currency=currency,
        subtotal=subtotal,
        discount=discount,
        tax_amount=tax_amount,
        cgst=cgst,
        sgst=sgst,
        igst=igst,
        final_amount=final_amount,
        line_items=line_items,
        field_provenance=provenance,
        overall_confidence=overall_conf,
        method=method_name,
        is_fallback=True,
        warnings=warnings,
        prompt_injection_detected=prompt_injection_detected,
        raw_text_snippet=sanitized_text[:2000],
    )
