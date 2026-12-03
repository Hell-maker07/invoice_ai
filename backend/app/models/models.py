from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Vendor(Base):
    __tablename__ = "vendors"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    code = Column(String(64), unique=True, nullable=False, index=True)
    tax_id = Column(String(128), nullable=True, index=True)
    address = Column(Text, nullable=True)
    email = Column(String(255), nullable=True)
    default_currency = Column(String(10), nullable=False, default="USD")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    purchase_orders = relationship("PurchaseOrder", back_populates="vendor", cascade="all, delete-orphan")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    po_number = Column(String(100), unique=True, nullable=False, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True)
    po_date = Column(String(32), nullable=False)
    currency = Column(String(10), nullable=False, default="USD")
    tax_rate = Column(Numeric(10, 4), nullable=False, default=Decimal("0.0000"))
    discount_amount = Column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    expected_subtotal = Column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    expected_tax = Column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    expected_total = Column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    status = Column(String(50), nullable=False, default="OPEN")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    vendor = relationship("Vendor", back_populates="purchase_orders")
    items = relationship("PurchaseOrderItem", back_populates="purchase_order", cascade="all, delete-orphan")


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id = Column(Integer, primary_key=True, index=True)
    purchase_order_id = Column(Integer, ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    sku = Column(String(100), nullable=True, index=True)
    description = Column(String(500), nullable=False)
    ordered_quantity = Column(Numeric(14, 4), nullable=False)
    unit_price = Column(Numeric(14, 4), nullable=False)
    tax_rate = Column(Numeric(10, 4), nullable=False, default=Decimal("0.0000"))
    discount_amount = Column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    line_total = Column(Numeric(14, 4), nullable=False)

    purchase_order = relationship("PurchaseOrder", back_populates="items")


class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(1000), nullable=False)
    file_type = Column(String(32), nullable=False)
    file_hash = Column(String(128), nullable=True, index=True)

    invoice_number = Column(String(128), nullable=True, index=True)
    invoice_date = Column(String(64), nullable=True)
    due_date = Column(String(64), nullable=True)
    vendor_name = Column(String(255), nullable=True, index=True)
    vendor_address = Column(Text, nullable=True)
    vendor_tax_id = Column(String(128), nullable=True)
    po_number = Column(String(128), nullable=True, index=True)
    currency = Column(String(10), nullable=True)

    subtotal = Column(Numeric(14, 4), nullable=True)
    discount = Column(Numeric(14, 4), nullable=True)
    tax_amount = Column(Numeric(14, 4), nullable=True)
    cgst = Column(Numeric(14, 4), nullable=True)
    sgst = Column(Numeric(14, 4), nullable=True)
    igst = Column(Numeric(14, 4), nullable=True)
    final_amount = Column(Numeric(14, 4), nullable=True)

    status = Column(String(50), nullable=False, default="PROCESSING", index=True)
    decision = Column(String(50), nullable=True, index=True)
    processing_time_ms = Column(Integer, nullable=True)
    extraction_method = Column(String(64), nullable=True)
    extraction_confidence = Column(Float, nullable=True)
    matched_po_id = Column(Integer, ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    line_items = relationship("InvoiceLineItem", back_populates="invoice", cascade="all, delete-orphan")
    extraction_results = relationship("ExtractionResult", back_populates="invoice", cascade="all, delete-orphan")
    verification_result = relationship("VerificationResult", back_populates="invoice", uselist=False, cascade="all, delete-orphan")
    discrepancies = relationship("Discrepancy", back_populates="invoice", cascade="all, delete-orphan")
    execution_logs = relationship("AgentExecutionLog", back_populates="invoice", cascade="all, delete-orphan", order_by="AgentExecutionLog.step_number")
    review_records = relationship("HumanReviewRecord", back_populates="invoice", cascade="all, delete-orphan")
    matched_po = relationship("PurchaseOrder")


class InvoiceLineItem(Base):
    __tablename__ = "invoice_line_items"

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    sku = Column(String(100), nullable=True)
    description = Column(String(500), nullable=False)
    quantity = Column(Numeric(14, 4), nullable=True)
    unit_price = Column(Numeric(14, 4), nullable=True)
    tax_rate = Column(Numeric(10, 4), nullable=True)
    discount = Column(Numeric(14, 4), nullable=True)
    line_total = Column(Numeric(14, 4), nullable=True)
    confidence = Column(Float, nullable=True)
    source_page = Column(Integer, nullable=True)
    source_evidence = Column(Text, nullable=True)

    invoice = relationship("Invoice", back_populates="line_items")


class ExtractionResult(Base):
    __tablename__ = "extraction_results"

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number = Column(Integer, nullable=False, default=1)
    method = Column(String(64), nullable=False)  # gemini_api | local_fallback_parser | ocr_fallback
    is_fallback = Column(Boolean, nullable=False, default=False)
    overall_confidence = Column(Float, nullable=False, default=0.0)
    raw_text_snippet = Column(Text, nullable=True)
    extracted_payload = Column(JSON, nullable=False)
    field_provenance = Column(JSON, nullable=False, default=dict)
    warnings = Column(JSON, nullable=False, default=list)
    prompt_injection_detected = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    invoice = relationship("Invoice", back_populates="extraction_results")


class VerificationResult(Base):
    __tablename__ = "verification_results"

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    decision = Column(String(50), nullable=False, index=True)  # VERIFIED | REVIEW REQUIRED | DISCREPANCY DETECTED
    summary = Column(Text, nullable=False)
    po_match_status = Column(String(64), nullable=False)  # EXACT_MATCH | NO_MATCH | AMBIGUOUS | MISSING_PO_REF
    recalculated_subtotal = Column(Numeric(14, 4), nullable=True)
    recalculated_discount = Column(Numeric(14, 4), nullable=True)
    recalculated_tax = Column(Numeric(14, 4), nullable=True)
    recalculated_total = Column(Numeric(14, 4), nullable=True)
    comparison_details = Column(JSON, nullable=False, default=dict)
    recalculation_details = Column(JSON, nullable=False, default=dict)
    guardrail_flags = Column(JSON, nullable=False, default=list)
    report_pdf_path = Column(String(1000), nullable=True)
    report_json_path = Column(String(1000), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    invoice = relationship("Invoice", back_populates="verification_result")


class Discrepancy(Base):
    __tablename__ = "discrepancies"

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    discrepancy_type = Column(String(100), nullable=False, index=True)
    severity = Column(String(32), nullable=False, index=True)  # LOW | MEDIUM | HIGH | CRITICAL
    field_name = Column(String(100), nullable=True)
    expected_value = Column(String(255), nullable=True)
    actual_value = Column(String(255), nullable=True)
    difference = Column(String(255), nullable=True)
    evidence = Column(Text, nullable=False)
    explanation = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    invoice = relationship("Invoice", back_populates="discrepancies")


class AgentExecutionLog(Base):
    __tablename__ = "agent_execution_logs"

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    step_number = Column(Integer, nullable=False)
    stage_name = Column(String(100), nullable=False)
    tool_called = Column(String(100), nullable=False)
    input_summary = Column(Text, nullable=False)
    output_summary = Column(Text, nullable=False)
    status = Column(String(32), nullable=False)  # SUCCESS | WARNING | RETRY | FAILED | ESCALATED
    reason_for_next_action = Column(Text, nullable=False)
    duration_ms = Column(Integer, nullable=False, default=0)
    warnings = Column(JSON, nullable=False, default=list)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    invoice = relationship("Invoice", back_populates="execution_logs")


class HumanReviewRecord(Base):
    __tablename__ = "human_review_records"

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    original_agent_decision = Column(String(50), nullable=False)
    escalation_reason = Column(Text, nullable=False)
    missing_fields = Column(JSON, nullable=False, default=list)
    evidence_summary = Column(JSON, nullable=False, default=list)
    status = Column(String(32), nullable=False, default="PENDING", index=True)  # PENDING | RESOLVED
    reviewer_name = Column(String(128), nullable=True)
    reviewer_decision = Column(String(50), nullable=True)  # APPROVED_EXCEPTION | REJECTED_INVOICE | CONFIRMED_DISCREPANCY | REQUEST_RESUBMISSION
    reviewer_notes = Column(Text, nullable=True)
    decision_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    invoice = relationship("Invoice", back_populates="review_records")


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"

    id = Column(Integer, primary_key=True, index=True)
    run_name = Column(String(128), nullable=False)
    dataset_size = Column(Integer, nullable=False)
    accuracy_metrics = Column(JSON, nullable=False)
    workflow_metrics = Column(JSON, nullable=False)
    operational_metrics = Column(JSON, nullable=False)
    per_case_results = Column(JSON, nullable=False)
    environment_notes = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
