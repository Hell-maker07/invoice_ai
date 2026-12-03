from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class FieldProvenance(BaseModel):
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    page_number: Optional[int] = Field(default=None, ge=1)
    evidence: Optional[str] = None
    uncertain: bool = False


class ExtractedLineItem(BaseModel):
    description: str = Field(..., min_length=1)
    sku: Optional[str] = None
    quantity: Optional[Decimal] = None
    unit_price: Optional[Decimal] = None
    tax_rate: Optional[Decimal] = None
    discount: Optional[Decimal] = Decimal("0.00")
    line_total: Optional[Decimal] = None
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    source_page: Optional[int] = Field(default=1, ge=1)
    source_evidence: Optional[str] = None

    @field_validator("quantity", "unit_price", "tax_rate", "discount", "line_total", mode="before")
    @classmethod
    def coerce_decimal(cls, v: Any) -> Optional[Decimal]:
        if v is None or v == "":
            return None
        if isinstance(v, Decimal):
            return v
        try:
            cleaned = str(v).replace(",", "").replace("$", "").replace("₹", "").replace("€", "").strip()
            if not cleaned:
                return None
            return Decimal(cleaned)
        except Exception:
            return None


class ExtractedInvoiceSchema(BaseModel):
    """Strict schema validated against LLM or fallback extraction outputs."""
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    vendor_name: Optional[str] = None
    vendor_address: Optional[str] = None
    vendor_tax_id: Optional[str] = None
    po_number: Optional[str] = None
    currency: Optional[str] = None

    subtotal: Optional[Decimal] = None
    discount: Optional[Decimal] = None
    tax_amount: Optional[Decimal] = None
    cgst: Optional[Decimal] = None
    sgst: Optional[Decimal] = None
    igst: Optional[Decimal] = None
    final_amount: Optional[Decimal] = None

    line_items: List[ExtractedLineItem] = Field(default_factory=list)
    field_provenance: Dict[str, FieldProvenance] = Field(default_factory=dict)
    overall_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    method: str = "local_fallback_parser"
    is_fallback: bool = True
    warnings: List[str] = Field(default_factory=list)
    prompt_injection_detected: bool = False
    raw_text_snippet: Optional[str] = None

    @field_validator(
        "subtotal", "discount", "tax_amount", "cgst", "sgst", "igst", "final_amount",
        mode="before",
    )
    @classmethod
    def coerce_financial_decimal(cls, v: Any) -> Optional[Decimal]:
        if v is None or v == "":
            return None
        if isinstance(v, Decimal):
            return v
        try:
            cleaned = str(v).replace(",", "").replace("$", "").replace("₹", "").replace("€", "").strip()
            if not cleaned:
                return None
            return Decimal(cleaned)
        except Exception:
            return None
