from copy import deepcopy
from pathlib import Path
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routes_invoices import create_and_process_invoice, get_invoice_detail
from app.config import settings
from app.database.session import get_db
from app.models.models import Invoice
from app.schemas.api_schemas import InvoiceDetailOut
from sample_data.generate_samples import DEMO_SCENARIOS
from sample_data.invoice_doc_builder import render_invoice_pdf

router = APIRouter(prefix="/api/demo", tags=["Demo Scenarios"])


@router.get("/scenarios")
def list_demo_scenarios():
    return [
        {
            "key": s["key"],
            "title": s["title"],
            "expected_decision": s["expected_decision"],
            "description": s["description"],
            "filename": s["filename"],
        }
        for s in DEMO_SCENARIOS.values()
    ]


@router.post("/run/{scenario_key}", response_model=InvoiceDetailOut)
def run_demo_scenario(
    scenario_key: str,
    background_tasks: BackgroundTasks,
    background: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if scenario_key not in DEMO_SCENARIOS:
        raise HTTPException(status_code=404, detail=f"Unknown demo scenario '{scenario_key}'.")

    scenario = DEMO_SCENARIOS[scenario_key]
    spec = deepcopy(scenario["spec"])

    # If the canonical demo invoice_number already exists in DB, assign a fresh unique
    # suffix so presenters can re-run the 1-click demo repeatedly without triggering
    # duplicate-invoice detection (manual re-upload still triggers duplicate detection).
    base_num = spec.get("invoice_number")
    if base_num and db.query(Invoice).filter(Invoice.invoice_number == base_num).first():
        spec["invoice_number"] = f"{base_num}-R{uuid.uuid4().hex[:4].upper()}"

    tmp_pdf = settings.upload_path / f"demo_{scenario_key}_{uuid.uuid4().hex[:6]}.pdf"
    try:
        render_invoice_pdf(tmp_pdf, spec)
        content = tmp_pdf.read_bytes()
    finally:
        tmp_pdf.unlink(missing_ok=True)

    invoice = create_and_process_invoice(
        db=db,
        filename=scenario["filename"],
        content=content,
        background=background,
        background_tasks=background_tasks,
    )
    return get_invoice_detail(invoice.id, db)
