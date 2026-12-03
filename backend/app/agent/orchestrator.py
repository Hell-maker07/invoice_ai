import time
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.agent.state import AgentStage, AgentState
from app.config import settings
from app.extraction.pdf_ocr import DocumentReadError
from app.models.models import (
    AgentExecutionLog,
    Discrepancy,
    ExtractionResult,
    Invoice,
    InvoiceLineItem,
    VerificationResult,
)
from app.tools.verification_tools import build_default_tool_registry
from app.verification.guardrails import ValidationReport
from app.verification.matcher import POMatchResult


class InvoiceVerificationAgent:
    """
    Autonomous Invoice Verification Agent implementing an explicit auditable state
    machine with perception, planning, whitelisted tool invocation, observation,
    adaptive retry/lookup, and human escalation.
    """

    def __init__(self, db: Session, report_dir: Path | None = None) -> None:
        self.db = db
        self.report_dir = report_dir
        self.tools = build_default_tool_registry()

    def _log_step(
        self,
        state: AgentState,
        stage: AgentStage,
        tool_called: str,
        input_summary: str,
        output_summary: str,
        status: str,
        reason_for_next_action: str,
        duration_ms: int,
        warnings: Optional[List[str]] = None,
        commit: bool = True,
    ) -> None:
        state.step_counter += 1
        warn_list = warnings or []
        log_row = AgentExecutionLog(
            invoice_id=state.invoice_id,
            step_number=state.step_counter,
            stage_name=stage.value,
            tool_called=tool_called,
            input_summary=input_summary,
            output_summary=output_summary,
            status=status,
            reason_for_next_action=reason_for_next_action,
            duration_ms=duration_ms,
            warnings=warn_list,
        )
        self.db.add(log_row)
        if commit:
            self.db.commit()

        state.trace_entries.append(
            {
                "step_number": state.step_counter,
                "stage_name": stage.value,
                "tool_called": tool_called,
                "input_summary": input_summary,
                "output_summary": output_summary,
                "status": status,
                "reason_for_next_action": reason_for_next_action,
                "duration_ms": duration_ms,
                "warnings": warn_list,
            }
        )

    def _persist_extraction(
        self, invoice: Invoice, state: AgentState, attempt: int, extracted
    ) -> None:
        ext_record = ExtractionResult(
            invoice_id=invoice.id,
            attempt_number=attempt,
            method=extracted.method,
            is_fallback=extracted.is_fallback,
            overall_confidence=extracted.overall_confidence,
            raw_text_snippet=extracted.raw_text_snippet,
            extracted_payload=extracted.model_dump(mode="json"),
            field_provenance={
                k: v.model_dump(mode="json") for k, v in extracted.field_provenance.items()
            },
            warnings=extracted.warnings,
            prompt_injection_detected=extracted.prompt_injection_detected,
        )
        self.db.add(ext_record)
        self.db.commit()

    def _populate_invoice_fields(self, invoice: Invoice, extracted) -> None:
        invoice.invoice_number = extracted.invoice_number
        invoice.invoice_date = extracted.invoice_date
        invoice.due_date = extracted.due_date
        invoice.vendor_name = extracted.vendor_name
        invoice.vendor_address = extracted.vendor_address
        invoice.vendor_tax_id = extracted.vendor_tax_id
        invoice.po_number = extracted.po_number
        invoice.currency = extracted.currency
        invoice.subtotal = extracted.subtotal
        invoice.discount = extracted.discount
        invoice.tax_amount = extracted.tax_amount
        invoice.cgst = extracted.cgst
        invoice.sgst = extracted.sgst
        invoice.igst = extracted.igst
        invoice.final_amount = extracted.final_amount
        invoice.extraction_method = extracted.method
        invoice.extraction_confidence = extracted.overall_confidence

        # Clear prior line items if re-running
        self.db.query(InvoiceLineItem).filter(InvoiceLineItem.invoice_id == invoice.id).delete()
        for item in extracted.line_items:
            self.db.add(
                InvoiceLineItem(
                    invoice_id=invoice.id,
                    sku=item.sku,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    tax_rate=item.tax_rate,
                    discount=item.discount,
                    line_total=item.line_total,
                    confidence=item.confidence,
                    source_page=item.source_page,
                    source_evidence=item.source_evidence,
                )
            )
        self.db.commit()

    def run(self, invoice_id: int) -> Invoice:
        overall_start = time.perf_counter()
        invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise ValueError(f"Invoice {invoice_id} not found.")

        state = AgentState(
            invoice_id=invoice.id,
            file_path=invoice.file_path,
            filename=invoice.filename,
        )

        # Stage 1: Upload invoice
        t0 = time.perf_counter()
        self._log_step(
            state=state,
            stage=AgentStage.UPLOAD_INVOICE,
            tool_called="ingest_document",
            input_summary=f"File '{invoice.filename}' ({invoice.file_type})",
            output_summary=f"Document stored and queued with SHA-256 hash {(invoice.file_hash or '')[:12]}...",
            status="SUCCESS",
            reason_for_next_action="Proceed to extract structured invoice fields via PyMuPDF/Tesseract & extractor.",
            duration_ms=int((time.perf_counter() - t0) * 1000) + 1,
        )

        # Stage 2: Extract structured fields (with adaptive retry guardrail)
        state.current_stage = AgentStage.EXTRACT_STRUCTURED_FIELDS
        attempt = 1
        try:
            t1 = time.perf_counter()
            extracted, doc_meta = self.tools.invoke(
                "extract_invoice", file_path=state.file_path, is_retry=False
            )
            dur1 = int((time.perf_counter() - t1) * 1000)
            self._persist_extraction(invoice, state, attempt=attempt, extracted=extracted)
            state.extracted = extracted

            if (
                extracted.overall_confidence < settings.MIN_EXTRACTION_CONFIDENCE
                and state.extraction_retries < settings.MAX_EXTRACTION_RETRIES
            ):
                self._log_step(
                    state=state,
                    stage=AgentStage.EXTRACT_STRUCTURED_FIELDS,
                    tool_called="extract_invoice",
                    input_summary=f"Attempt 1 on '{invoice.filename}'",
                    output_summary=(
                        f"Low extraction confidence ({extracted.overall_confidence:.2f} < "
                        f"{settings.MIN_EXTRACTION_CONFIDENCE:.2f}) via {extracted.method}."
                    ),
                    status="RETRY",
                    reason_for_next_action="Low confidence guardrail triggered: retrying extract_invoice() once with alternative OCR/parsing pass.",
                    duration_ms=dur1,
                    warnings=extracted.warnings,
                )

                state.extraction_retries += 1
                attempt += 1
                t_retry = time.perf_counter()
                retry_extracted, _ = self.tools.invoke(
                    "extract_invoice", file_path=state.file_path, is_retry=True
                )
                dur_retry = int((time.perf_counter() - t_retry) * 1000)
                self._persist_extraction(invoice, state, attempt=attempt, extracted=retry_extracted)

                if retry_extracted.overall_confidence > extracted.overall_confidence:
                    state.extracted = retry_extracted

                next_reason = (
                    "Retry improved confidence above threshold; proceed to validation."
                    if state.extracted.overall_confidence >= settings.MIN_EXTRACTION_CONFIDENCE
                    else "Confidence remains below threshold after retry; proceed to validation so low-confidence guardrail escalates to human review."
                )
                self._log_step(
                    state=state,
                    stage=AgentStage.EXTRACT_STRUCTURED_FIELDS,
                    tool_called="extract_invoice",
                    input_summary=f"Attempt 2 (retry) on '{invoice.filename}'",
                    output_summary=(
                        f"Retry confidence={retry_extracted.overall_confidence:.2f}; "
                        f"selected confidence={state.extracted.overall_confidence:.2f} ({state.extracted.method})."
                    ),
                    status="WARNING" if state.extracted.overall_confidence < settings.MIN_EXTRACTION_CONFIDENCE else "SUCCESS",
                    reason_for_next_action=next_reason,
                    duration_ms=dur_retry,
                    warnings=state.extracted.warnings,
                )
            else:
                self._log_step(
                    state=state,
                    stage=AgentStage.EXTRACT_STRUCTURED_FIELDS,
                    tool_called="extract_invoice",
                    input_summary=f"Attempt 1 on '{invoice.filename}'",
                    output_summary=(
                        f"Extracted invoice #{extracted.invoice_number or 'N/A'}, "
                        f"{len(extracted.line_items)} line items, confidence={extracted.overall_confidence:.2f} ({extracted.method})."
                    ),
                    status="SUCCESS",
                    reason_for_next_action="Proceed to validate extracted fields, dates, numbers, and duplicate guardrails.",
                    duration_ms=dur1,
                    warnings=extracted.warnings,
                )

            self._populate_invoice_fields(invoice, state.extracted)

        except DocumentReadError as exc:
            dur_err = int((time.perf_counter() - overall_start) * 1000)
            state.fatal_extraction_error = str(exc)
            state.decision = "REVIEW REQUIRED"
            state.summary = f"Document could not be processed safely: {exc}"
            state.needs_human_review = True
            invoice.error_message = str(exc)
            invoice.extraction_method = "failed"
            invoice.extraction_confidence = 0.0
            self.db.commit()

            self._log_step(
                state=state,
                stage=AgentStage.EXTRACT_STRUCTURED_FIELDS,
                tool_called="extract_invoice",
                input_summary=f"File '{invoice.filename}'",
                output_summary=f"DocumentReadError: {exc}",
                status="FAILED",
                reason_for_next_action="Document is corrupt, empty, unsupported, or illegible; skip comparison and escalate directly to human review.",
                duration_ms=dur_err,
                warnings=[str(exc)],
            )
            return self._finalize_and_report(invoice, state, overall_start)

        # Stage 3: Validate information
        state.current_stage = AgentStage.VALIDATE_INFORMATION
        t2 = time.perf_counter()
        validation: ValidationReport = self.tools.invoke(
            "validate_invoice",
            db=self.db,
            invoice_id=invoice.id,
            extracted=state.extracted,
        )
        state.validation = validation
        dur2 = int((time.perf_counter() - t2) * 1000)
        val_status = "WARNING" if not validation.is_valid else "SUCCESS"
        val_summary = (
            f"Validation flags: {', '.join(validation.guardrail_flags)}"
            if validation.guardrail_flags
            else "All mandatory fields, dates, numeric checks, and uniqueness checks passed."
        )
        self._log_step(
            state=state,
            stage=AgentStage.VALIDATE_INFORMATION,
            tool_called="validate_invoice",
            input_summary=f"Invoice #{state.extracted.invoice_number or 'Missing'} | Vendor: {state.extracted.vendor_name or 'Missing'}",
            output_summary=val_summary,
            status=val_status,
            reason_for_next_action=(
                "Proceed to retrieve matching Purchase Order from database."
            ),
            duration_ms=dur2,
            warnings=validation.warnings,
        )

        # Stage 4: Retrieve matching PO (with adaptive safe alternative lookup)
        state.current_stage = AgentStage.RETRIEVE_MATCHING_PO
        t3 = time.perf_counter()
        po_match: POMatchResult = self.tools.invoke(
            "retrieve_purchase_order",
            db=self.db,
            extracted=state.extracted,
            allow_alternative_lookup=False,
        )
        dur3 = int((time.perf_counter() - t3) * 1000)

        if po_match.status in ("NO_MATCH", "MISSING_PO_REF") and not state.extracted.po_number:
            self._log_step(
                state=state,
                stage=AgentStage.RETRIEVE_MATCHING_PO,
                tool_called="retrieve_purchase_order",
                input_summary=f"PO ref: '{state.extracted.po_number or 'MISSING'}'",
                output_summary=po_match.notes,
                status="WARNING",
                reason_for_next_action="PO reference missing; adapting plan to run safe alternative lookup by vendor & SKUs.",
                duration_ms=dur3,
            )
            t3b = time.perf_counter()
            po_match = self.tools.invoke(
                "retrieve_purchase_order",
                db=self.db,
                extracted=state.extracted,
                allow_alternative_lookup=True,
            )
            dur3b = int((time.perf_counter() - t3b) * 1000)
            self._log_step(
                state=state,
                stage=AgentStage.RETRIEVE_MATCHING_PO,
                tool_called="retrieve_purchase_order",
                input_summary=f"Alternative lookup for vendor '{state.extracted.vendor_name or 'N/A'}'",
                output_summary=po_match.notes,
                status="WARNING" if po_match.status != "EXACT_MATCH" else "SUCCESS",
                reason_for_next_action=(
                    "Multiple candidate POs found; refusing to guess (AMBIGUOUS) and proceeding to financial recalculation + review escalation."
                    if po_match.status == "AMBIGUOUS"
                    else "Proceed to comparison/recalculation stage."
                ),
                duration_ms=dur3b,
            )
        else:
            self._log_step(
                state=state,
                stage=AgentStage.RETRIEVE_MATCHING_PO,
                tool_called="retrieve_purchase_order",
                input_summary=f"PO ref: '{state.extracted.po_number or 'MISSING'}'",
                output_summary=po_match.notes,
                status="SUCCESS" if po_match.matched_po else "WARNING",
                reason_for_next_action=(
                    f"Matched {po_match.matched_po.po_number}; proceed to compare invoice with PO."
                    if po_match.matched_po
                    else "No matching PO found; skip PO line comparison and proceed to independent financial recalculation."
                ),
                duration_ms=dur3,
            )

        state.po_match = po_match
        if po_match.matched_po:
            invoice.matched_po_id = po_match.matched_po.id
            self.db.commit()

        # Stage 5: Compare invoice and PO
        state.current_stage = AgentStage.COMPARE_INVOICE_AND_PO
        t4 = time.perf_counter()
        if po_match.matched_po and not validation.low_confidence:
            comparison = self.tools.invoke(
                "compare_invoice_with_po",
                extracted=state.extracted,
                po=po_match.matched_po,
            )
            state.comparison = comparison
            dur4 = int((time.perf_counter() - t4) * 1000)
            num_findings = len(comparison.get("findings", []))
            self._log_step(
                state=state,
                stage=AgentStage.COMPARE_INVOICE_AND_PO,
                tool_called="compare_invoice_with_po",
                input_summary=f"Invoice vs {po_match.matched_po.po_number} ({len(state.extracted.line_items)} vs {len(po_match.matched_po.items)} items)",
                output_summary=(
                    f"Comparison completed: {num_findings} PO mismatch finding(s) detected."
                    if num_findings
                    else "Vendor, currency, discount, and all line items match PO within tolerance."
                ),
                status="WARNING" if num_findings else "SUCCESS",
                reason_for_next_action="Proceed to independent Decimal arithmetic recalculation.",
                duration_ms=dur4,
            )
        else:
            dur4 = int((time.perf_counter() - t4) * 1000) + 1
            skip_reason = (
                "Low extraction confidence prevents reliable PO comparison."
                if validation.low_confidence
                else f"No unambiguous PO available ({po_match.status})."
            )
            self._log_step(
                state=state,
                stage=AgentStage.COMPARE_INVOICE_AND_PO,
                tool_called="compare_invoice_with_po",
                input_summary=f"PO status: {po_match.status}",
                output_summary=f"Comparison skipped: {skip_reason}",
                status="WARNING",
                reason_for_next_action="Proceed to independent Decimal recalculation of extracted invoice figures.",
                duration_ms=dur4,
            )

        # Stage 6: Recalculate financial values
        state.current_stage = AgentStage.RECALCULATE_FINANCIAL_VALUES
        t5 = time.perf_counter()
        recalculation = self.tools.invoke(
            "recalculate_invoice",
            extracted=state.extracted,
            matched_po=po_match.matched_po,
        )
        state.recalculation = recalculation
        dur5 = int((time.perf_counter() - t5) * 1000)
        recalc_ok = (
            recalculation["subtotal_within_tolerance"]
            and recalculation["tax_within_tolerance"]
            and recalculation["final_within_tolerance"]
            and not recalculation["gst_component_mismatch"]
        )
        self._log_step(
            state=state,
            stage=AgentStage.RECALCULATE_FINANCIAL_VALUES,
            tool_called="recalculate_invoice",
            input_summary=f"Currency {recalculation['currency']} | {len(state.extracted.line_items)} line items",
            output_summary=(
                f"Recalculated Subtotal={recalculation['recalculated_subtotal']}, "
                f"Tax={recalculation['recalculated_tax']}, Total={recalculation['recalculated_total']} "
                f"(Invoice Total={recalculation['extracted_final_amount']})."
            ),
            status="SUCCESS" if recalc_ok else "WARNING",
            reason_for_next_action="Combine validation, PO comparison, and recalculation evidence into final decision.",
            duration_ms=dur5,
        )

        # Stage 7: Combine results into a decision
        state.current_stage = AgentStage.COMBINE_RESULTS_AND_DECIDE
        t6 = time.perf_counter()
        classification = self.tools.invoke(
            "classify_discrepancies",
            validation=validation,
            po_match=po_match,
            comparison=state.comparison,
            recalculation=state.recalculation,
        )
        state.discrepancies = classification["discrepancies"]
        state.decision = classification["decision"]
        state.summary = classification["summary"]
        state.needs_human_review = classification["needs_human_review"]
        dur6 = int((time.perf_counter() - t6) * 1000)

        self._log_step(
            state=state,
            stage=AgentStage.COMBINE_RESULTS_AND_DECIDE,
            tool_called="classify_discrepancies",
            input_summary=f"{len(state.discrepancies)} discrepancies | Guardrails: {validation.guardrail_flags}",
            output_summary=f"Decision={state.decision}. {state.summary}",
            status="ESCALATED" if state.needs_human_review else "SUCCESS",
            reason_for_next_action=(
                "Generate PDF/JSON verification reports and create Human Review escalation case."
                if state.needs_human_review
                else "Generate PDF/JSON verification reports; no human intervention required."
            ),
            duration_ms=dur6,
        )

        return self._finalize_and_report(invoice, state, overall_start)

    def _finalize_and_report(
        self, invoice: Invoice, state: AgentState, overall_start: float
    ) -> Invoice:
        state.current_stage = AgentStage.GENERATE_REPORT_AND_ESCALATE
        t7 = time.perf_counter()

        # Persist discrepancies
        self.db.query(Discrepancy).filter(Discrepancy.invoice_id == invoice.id).delete()
        for d in state.discrepancies:
            self.db.add(
                Discrepancy(
                    invoice_id=invoice.id,
                    discrepancy_type=d["discrepancy_type"],
                    severity=d["severity"],
                    field_name=d.get("field_name"),
                    expected_value=d.get("expected_value"),
                    actual_value=d.get("actual_value"),
                    difference=d.get("difference"),
                    evidence=d["evidence"],
                    explanation=d["explanation"],
                )
            )
        human_reviews_payload: List[Dict[str, Any]] = []
        if state.needs_human_review:
            missing = state.validation.missing_fields if state.validation else []
            evidence = [
                {
                    "type": d["discrepancy_type"],
                    "severity": d["severity"],
                    "evidence": d["evidence"],
                    "explanation": d["explanation"],
                }
                for d in state.discrepancies
            ]
            if not evidence and state.fatal_extraction_error:
                evidence.append(
                    {
                        "type": "DOCUMENT_READ_ERROR",
                        "severity": "HIGH",
                        "evidence": state.fatal_extraction_error,
                        "explanation": "Document failed extraction or OCR.",
                    }
                )
            elif not evidence and state.po_match and state.po_match.candidate_po_numbers:
                evidence.append(
                    {
                        "type": "AMBIGUOUS_PO",
                        "severity": "MEDIUM",
                        "evidence": f"Candidate POs: {', '.join(state.po_match.candidate_po_numbers)}",
                        "explanation": state.po_match.notes,
                    }
                )
            elif not evidence and state.validation and state.validation.warnings:
                evidence.append(
                    {
                        "type": "VALIDATION_WARNING",
                        "severity": "MEDIUM",
                        "evidence": "; ".join(state.validation.warnings),
                        "explanation": state.summary,
                    }
                )

            review_rec = self.tools.invoke(
                "request_human_review",
                db=self.db,
                invoice_id=invoice.id,
                original_decision=state.decision,
                escalation_reason=state.summary,
                missing_fields=missing,
                evidence_summary=evidence,
            )
            human_reviews_payload.append(
                {
                    "id": review_rec.id,
                    "status": review_rec.status,
                    "original_agent_decision": review_rec.original_agent_decision,
                    "escalation_reason": review_rec.escalation_reason,
                    "reviewer_name": None,
                    "reviewer_decision": None,
                    "reviewer_notes": None,
                }
            )

        dur7 = int((time.perf_counter() - t7) * 1000)
        self._log_step(
            state=state,
            stage=AgentStage.GENERATE_REPORT_AND_ESCALATE,
            tool_called="request_human_review" if state.needs_human_review else "generate_verification_report",
            input_summary=f"Decision={state.decision}",
            output_summary=(
                f"Generated PDF & JSON reports. "
                + ("Created Human Review case." if state.needs_human_review else "Verification finalized autonomously.")
            ),
            status="ESCALATED" if state.needs_human_review else "SUCCESS",
            reason_for_next_action="Workflow complete.",
            duration_ms=dur7,
            commit=False,
        )

        # Generate JSON + PDF reports after full 8-stage trace is recorded
        report_paths = self.tools.invoke(
            "generate_verification_report",
            invoice=invoice,
            extracted=state.extracted,
            po_match=state.po_match,
            comparison=state.comparison,
            recalculation=state.recalculation,
            discrepancies=state.discrepancies,
            decision=state.decision,
            summary=state.summary,
            execution_trace=state.trace_entries,
            human_reviews=human_reviews_payload,
            report_dir=self.report_dir,
        )

        # Persist VerificationResult
        recalc = state.recalculation or {}
        self.db.query(VerificationResult).filter(
            VerificationResult.invoice_id == invoice.id
        ).delete()
        ver = VerificationResult(
            invoice_id=invoice.id,
            decision=state.decision,
            summary=state.summary,
            po_match_status=state.po_match.status if state.po_match else "NOT_APPLICABLE",
            recalculated_subtotal=Decimal(recalc["recalculated_subtotal"]) if recalc.get("recalculated_subtotal") else None,
            recalculated_discount=Decimal(recalc["invoice_discount"]) if recalc.get("invoice_discount") else None,
            recalculated_tax=Decimal(recalc["recalculated_tax"]) if recalc.get("recalculated_tax") else None,
            recalculated_total=Decimal(recalc["recalculated_total"]) if recalc.get("recalculated_total") else None,
            comparison_details=state.comparison or {},
            recalculation_details=recalc,
            guardrail_flags=state.validation.guardrail_flags if state.validation else ["DOCUMENT_READ_ERROR"],
            report_pdf_path=report_paths["pdf_path"],
            report_json_path=report_paths["json_path"],
        )
        self.db.add(ver)

        total_ms = int((time.perf_counter() - overall_start) * 1000)
        invoice.decision = state.decision
        invoice.processing_time_ms = total_ms
        invoice.status = (
            "FAILED"
            if state.fatal_extraction_error
            else (
                "REVIEW_PENDING"
                if state.needs_human_review
                else "COMPLETED"
            )
        )
        self.db.commit()

        self.db.refresh(invoice)
        return invoice
