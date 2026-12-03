import json
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models.models import Invoice
from app.reporting.pdf_report import render_pdf_report
from app.schemas.api_schemas import HumanReviewRecordOut

router = APIRouter(prefix="/api/invoices", tags=["Reports"])


def load_invoice_for_report(invoice_id: int, db: Session) -> Invoice:
    invoice = (
        db.query(Invoice)
        .options(joinedload(Invoice.verification_result), joinedload(Invoice.review_records))
        .filter(Invoice.id == invoice_id)
        .first()
    )
    if not invoice or not invoice.verification_result:
        raise HTTPException(status_code=404, detail="Verification report not found.")
    return invoice


def reviewed_report_payload(invoice: Invoice) -> dict:
    path = invoice.verification_result.report_json_path
    if not path or not Path(path).is_file():
        raise HTTPException(status_code=404, detail="JSON report file not found on disk.")
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    payload["human_reviews"] = [
        HumanReviewRecordOut.model_validate(review).model_dump(mode="json")
        for review in invoice.review_records
    ]
    return payload


@router.get("/{invoice_id}/report/pdf")
def download_pdf_report(invoice_id: int, db: Session = Depends(get_db)):
    invoice = load_invoice_for_report(invoice_id, db)
    filename = f"InvoiceGuard_Report_{invoice.invoice_number or invoice.id}.pdf"
    if any(review.status == "RESOLVED" for review in invoice.review_records):
        payload = reviewed_report_payload(invoice)
        return Response(
            content=render_pdf_report(invoice.id, payload),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}"},
        )
    path = invoice.verification_result.report_pdf_path
    if not path or not Path(path).is_file():
        raise HTTPException(status_code=404, detail="PDF report file not found on disk.")
    return FileResponse(path=path, media_type="application/pdf", filename=filename)


@router.get("/{invoice_id}/report/json")
def download_json_report(invoice_id: int, db: Session = Depends(get_db)):
    invoice = load_invoice_for_report(invoice_id, db)
    filename = f"InvoiceGuard_Report_{invoice.invoice_number or invoice.id}.json"
    if any(review.status == "RESOLVED" for review in invoice.review_records):
        return JSONResponse(
            content=reviewed_report_payload(invoice),
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}"},
        )
    path = invoice.verification_result.report_json_path
    if not path or not Path(path).is_file():
        raise HTTPException(status_code=404, detail="JSON report file not found on disk.")
    return FileResponse(path=path, media_type="application/json", filename=filename)
