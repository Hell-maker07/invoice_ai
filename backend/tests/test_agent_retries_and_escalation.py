import pytest

from app.agent.orchestrator import InvoiceVerificationAgent
from app.models.models import Invoice
from app.tools.registry import ToolExecutionGuardrailError
from app.tools.verification_tools import build_default_tool_registry
from sample_data.invoice_doc_builder import render_invoice_pdf, render_scanned_pdf_or_image


def test_tool_execution_guardrail_blocks_unregistered_tools():
    reg = build_default_tool_registry()
    with pytest.raises(ToolExecutionGuardrailError):
        reg.invoke("run_arbitrary_shell_command", cmd="rm -rf /")


def test_agent_low_confidence_retry_and_escalation(db_session, tmp_path):
    low_scan = tmp_path / "blurry.png"
    render_scanned_pdf_or_image(
        low_scan,
        {
            "invoice_number": "INV-BLUR-1",
            "invoice_date": "2026-11-20",
            "po_number": "PO-2026-1001",
            "currency": "USD",
            "vendor_name": "Apex Industrial Supplies Ltd.",
            "items": [
                {
                    "sku": "SKU-IND-101",
                    "description": "Industrial Hydraulic Valve 2-Inch",
                    "quantity": "10",
                    "unit_price": "125.00",
                    "line_total": "1250.00",
                }
            ],
            "subtotal": "1250.00",
            "final_amount": "1250.00",
        },
        as_png=True,
        blur_radius=2.2,
        low_contrast=True,
    )
    inv = Invoice(
        filename="blurry.png",
        file_path=str(low_scan),
        file_type="PNG",
        status="PROCESSING",
    )
    db_session.add(inv)
    db_session.commit()
    db_session.refresh(inv)

    agent = InvoiceVerificationAgent(db_session)
    processed = agent.run(inv.id)

    assert processed.decision == "REVIEW REQUIRED"
    assert any(log.status == "RETRY" for log in processed.execution_logs)
    assert len(processed.extraction_results) == 2
    assert len(processed.review_records) == 1


def test_agent_full_verified_trace(db_session, tmp_path):
    clean_pdf = tmp_path / "clean.pdf"
    render_invoice_pdf(
        clean_pdf,
        {
            "invoice_number": "INV-CLEAN-77",
            "invoice_date": "2026-11-20",
            "po_number": "PO-2026-1001",
            "currency": "USD",
            "vendor_name": "Apex Industrial Supplies Ltd.",
            "items": [
                {"sku": "SKU-IND-101", "description": "Industrial Hydraulic Valve 2-Inch", "quantity": "10", "unit_price": "125.00", "tax_rate_pct": "8.0", "line_total": "1250.00"},
                {"sku": "SKU-IND-204", "description": "Stainless Steel Pressure Gauge", "quantity": "25", "unit_price": "32.00", "tax_rate_pct": "8.0", "line_total": "800.00"},
                {"sku": "SKU-IND-309", "description": "High-Temp Silicone Gasket Kit", "quantity": "50", "unit_price": "14.50", "tax_rate_pct": "8.0", "line_total": "725.00"},
            ],
            "subtotal": "2775.00",
            "discount": "0.00",
            "tax_amount": "222.00",
            "final_amount": "2997.00",
        },
    )
    inv = Invoice(
        filename="clean.pdf",
        file_path=str(clean_pdf),
        file_type="PDF",
        status="PROCESSING",
    )
    db_session.add(inv)
    db_session.commit()
    db_session.refresh(inv)

    processed = InvoiceVerificationAgent(db_session).run(inv.id)
    assert processed.decision == "VERIFIED"
    assert len(processed.execution_logs) >= 8
    assert len(processed.review_records) == 0
    assert processed.verification_result.report_pdf_path is not None
    assert processed.verification_result.report_json_path is not None
