from dataclasses import dataclass, field
import re
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload

from app.models.models import PurchaseOrder
from app.schemas.extraction import ExtractedInvoiceSchema


def normalize_text(val: Optional[str]) -> str:
    if not val:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", val.lower())
    return " ".join(cleaned.split())


def token_similarity(a: Optional[str], b: Optional[str]) -> float:
    ta = set(normalize_text(a).split())
    tb = set(normalize_text(b).split())
    if not ta or not tb:
        return 0.0
    # Drop generic legal suffixes for fair vendor matching
    stopwords = {"ltd", "limited", "inc", "corp", "llc", "pvt", "co", "company"}
    ta_clean = ta - stopwords or ta
    tb_clean = tb - stopwords or tb
    inter = ta_clean & tb_clean
    union = ta_clean | tb_clean
    return len(inter) / len(union)


@dataclass
class POMatchResult:
    status: str  # EXACT_MATCH | ALTERNATIVE_UNIQUE_MATCH | NO_MATCH | AMBIGUOUS | MISSING_PO_REF
    matched_po: Optional[PurchaseOrder] = None
    candidate_po_numbers: List[str] = field(default_factory=list)
    notes: str = ""


def lookup_purchase_order(
    db: Session,
    extracted: ExtractedInvoiceSchema,
    allow_alternative_lookup: bool = False,
) -> POMatchResult:
    """
    Guardrail #4 (PO Matching Guardrail):
    Prioritize exact PO number matching. When PO number is missing or fuzzy lookup is
    requested, never arbitrarily pick one if multiple candidates match.
    """
    all_pos = (
        db.query(PurchaseOrder)
        .options(joinedload(PurchaseOrder.vendor), joinedload(PurchaseOrder.items))
        .all()
    )

    po_ref = (extracted.po_number or "").strip()

    if po_ref:
        # Exact case-insensitive match
        for po in all_pos:
            if po.po_number.strip().upper() == po_ref.upper():
                return POMatchResult(
                    status="EXACT_MATCH",
                    matched_po=po,
                    candidate_po_numbers=[po.po_number],
                    notes=f"Exact PO number match found: {po.po_number}.",
                )

        # Normalized punctuation-insensitive match (only if unique)
        norm_ref = re.sub(r"[^A-Z0-9]", "", po_ref.upper())
        norm_hits = [
            po for po in all_pos if re.sub(r"[^A-Z0-9]", "", po.po_number.upper()) == norm_ref
        ]
        if len(norm_hits) == 1:
            return POMatchResult(
                status="EXACT_MATCH",
                matched_po=norm_hits[0],
                candidate_po_numbers=[norm_hits[0].po_number],
                notes=f"Normalized PO reference '{po_ref}' matched {norm_hits[0].po_number}.",
            )

        return POMatchResult(
            status="NO_MATCH",
            matched_po=None,
            candidate_po_numbers=[],
            notes=f"Purchase order '{po_ref}' was not found in the PO database.",
        )

    # PO reference is missing from the invoice
    if not allow_alternative_lookup:
        return POMatchResult(
            status="MISSING_PO_REF",
            matched_po=None,
            candidate_po_numbers=[],
            notes="Invoice does not contain a Purchase Order number.",
        )

    # Safe alternative lookup by vendor similarity + SKU/item overlap
    inv_skus = {item.sku.strip().upper() for item in extracted.line_items if item.sku}
    candidates: List[PurchaseOrder] = []
    for po in all_pos:
        vendor_sim = token_similarity(
            extracted.vendor_name, po.vendor.name if po.vendor else ""
        )
        po_skus = {item.sku.strip().upper() for item in po.items if item.sku}
        sku_overlap = len(inv_skus & po_skus) > 0 if (inv_skus and po_skus) else False
        if vendor_sim >= 0.55 and (sku_overlap or not inv_skus):
            candidates.append(po)

    if len(candidates) > 1:
        return POMatchResult(
            status="AMBIGUOUS",
            matched_po=None,
            candidate_po_numbers=[c.po_number for c in candidates],
            notes=(
                f"Ambiguous PO match: {len(candidates)} candidate POs match vendor "
                f"'{extracted.vendor_name}' ({', '.join(c.po_number for c in candidates)}). "
                "Human review required."
            ),
        )

    if len(candidates) == 1:
        # Even when 1 candidate matches vendor, a missing PO number still requires caution
        # unless SKUs and vendor match cleanly; still record missing PO ref as a warning/flag.
        return POMatchResult(
            status="ALTERNATIVE_UNIQUE_MATCH",
            matched_po=candidates[0],
            candidate_po_numbers=[candidates[0].po_number],
            notes=(
                f"Alternative lookup found unique candidate {candidates[0].po_number} "
                f"for vendor '{extracted.vendor_name}'."
            ),
        )

    return POMatchResult(
        status="MISSING_PO_REF",
        matched_po=None,
        candidate_po_numbers=[],
        notes="PO number is missing and safe alternative lookup found no matching PO.",
    )
