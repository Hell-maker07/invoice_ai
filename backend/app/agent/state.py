from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from app.schemas.extraction import ExtractedInvoiceSchema
from app.verification.guardrails import ValidationReport
from app.verification.matcher import POMatchResult


class AgentStage(str, Enum):
    UPLOAD_INVOICE = "Upload invoice"
    EXTRACT_STRUCTURED_FIELDS = "Extract structured fields"
    VALIDATE_INFORMATION = "Validate information"
    RETRIEVE_MATCHING_PO = "Retrieve matching PO"
    COMPARE_INVOICE_AND_PO = "Compare invoice and PO"
    RECALCULATE_FINANCIAL_VALUES = "Recalculate financial values"
    COMBINE_RESULTS_AND_DECIDE = "Combine results into a decision"
    GENERATE_REPORT_AND_ESCALATE = "Generate report and escalate if needed"


@dataclass
class AgentState:
    invoice_id: int
    file_path: str
    filename: str
    current_stage: AgentStage = AgentStage.UPLOAD_INVOICE
    extraction_retries: int = 0
    extracted: Optional[ExtractedInvoiceSchema] = None
    validation: Optional[ValidationReport] = None
    po_match: Optional[POMatchResult] = None
    comparison: Optional[Dict[str, Any]] = None
    recalculation: Optional[Dict[str, Any]] = None
    discrepancies: List[Dict[str, Any]] = field(default_factory=list)
    decision: str = "REVIEW REQUIRED"
    summary: str = ""
    needs_human_review: bool = False
    warnings: List[str] = field(default_factory=list)
    trace_entries: List[Dict[str, Any]] = field(default_factory=list)
    step_counter: int = 0
    fatal_extraction_error: Optional[str] = None
