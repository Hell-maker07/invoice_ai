from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class InvoiceLineItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: Optional[str]
    description: str
    quantity: Optional[Decimal]
    unit_price: Optional[Decimal]
    tax_rate: Optional[Decimal]
    discount: Optional[Decimal]
    line_total: Optional[Decimal]
    confidence: Optional[float]
    source_page: Optional[int]
    source_evidence: Optional[str]


class DiscrepancyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    discrepancy_type: str
    severity: str
    field_name: Optional[str]
    expected_value: Optional[str]
    actual_value: Optional[str]
    difference: Optional[str]
    evidence: str
    explanation: str
    created_at: datetime


class AgentExecutionLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    step_number: int
    stage_name: str
    tool_called: str
    input_summary: str
    output_summary: str
    status: str
    reason_for_next_action: str
    duration_ms: int
    warnings: List[str] = Field(default_factory=list)
    timestamp: datetime


class VerificationResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    decision: str
    summary: str
    po_match_status: str
    recalculated_subtotal: Optional[Decimal]
    recalculated_discount: Optional[Decimal]
    recalculated_tax: Optional[Decimal]
    recalculated_total: Optional[Decimal]
    comparison_details: Dict[str, Any] = Field(default_factory=dict)
    recalculation_details: Dict[str, Any] = Field(default_factory=dict)
    guardrail_flags: List[str] = Field(default_factory=list)
    report_pdf_path: Optional[str]
    report_json_path: Optional[str]
    created_at: datetime


class HumanReviewRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    invoice_id: int
    original_agent_decision: str
    escalation_reason: str
    missing_fields: List[str] = Field(default_factory=list)
    evidence_summary: List[Any] = Field(default_factory=list)
    status: str
    reviewer_name: Optional[str]
    reviewer_decision: Optional[str]
    reviewer_notes: Optional[str]
    decision_reason: Optional[str]
    created_at: datetime
    reviewed_at: Optional[datetime]


class HumanReviewResolveRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reviewer_name: str = Field(..., min_length=2, max_length=128)
    reviewer_decision: str = Field(
        ...,
        pattern="^(APPROVED_EXCEPTION|REJECTED_INVOICE|CONFIRMED_DISCREPANCY|REQUEST_RESUBMISSION)$",
    )
    decision_reason: str = Field(..., min_length=5, max_length=2000)
    reviewer_notes: Optional[str] = Field(default=None, max_length=2000)


class ExtractionResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    attempt_number: int
    method: str
    is_fallback: bool
    overall_confidence: float
    raw_text_snippet: Optional[str]
    extracted_payload: Dict[str, Any]
    field_provenance: Dict[str, Any]
    warnings: List[str]
    prompt_injection_detected: bool
    created_at: datetime


class InvoiceSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    filename: str
    file_type: str
    invoice_number: Optional[str]
    invoice_date: Optional[str]
    vendor_name: Optional[str]
    po_number: Optional[str]
    currency: Optional[str]
    final_amount: Optional[Decimal]
    status: str
    decision: Optional[str]
    processing_time_ms: Optional[int]
    extraction_method: Optional[str]
    extraction_confidence: Optional[float]
    created_at: datetime


class InvoiceDetailOut(InvoiceSummaryOut):
    file_path: str
    due_date: Optional[str]
    vendor_address: Optional[str]
    vendor_tax_id: Optional[str]
    subtotal: Optional[Decimal]
    discount: Optional[Decimal]
    tax_amount: Optional[Decimal]
    cgst: Optional[Decimal]
    sgst: Optional[Decimal]
    igst: Optional[Decimal]
    matched_po_id: Optional[int]
    error_message: Optional[str]
    line_items: List[InvoiceLineItemOut] = Field(default_factory=list)
    extraction_results: List[ExtractionResultOut] = Field(default_factory=list)
    verification_result: Optional[VerificationResultOut] = None
    discrepancies: List[DiscrepancyOut] = Field(default_factory=list)
    execution_logs: List[AgentExecutionLogOut] = Field(default_factory=list)
    review_records: List[HumanReviewRecordOut] = Field(default_factory=list)


class DashboardStatsOut(BaseModel):
    total_invoices: int
    verified_count: int
    discrepancy_count: int
    review_required_count: int
    pending_reviews_count: int
    avg_processing_time_ms: float
    verification_success_rate: float
    status_distribution: Dict[str, int]
    recent_invoices: List[InvoiceSummaryOut]
    processing_trends: List[Dict[str, Any]]
    total_pos: int
