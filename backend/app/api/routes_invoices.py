import hashlib
import io
import logging
from pathlib import Path
from typing import List, Optional
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
import pymupdf
from PIL import Image
from sqlalchemy.orm import Session, joinedload

from app.agent.orchestrator import InvoiceVerificationAgent
from app.config import settings
from app.database.session import SessionLocal, get_db
from app.extraction.pdf_ocr import SUPPORTED_EXTENSIONS
from app.models.models import Invoice
from app.schemas.api_schemas import InvoiceDetailOut, InvoiceSummaryOut

router = APIRouter(prefix="/api/invoices", tags=["Invoices"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
logger = logging.getLogger(__name__)


def _process_invoice(db: Session, invoice_id: int) -> Invoice:
    try:
        return InvoiceVerificationAgent(db).run(invoice_id)
    except Exception:
        db.rollback()
        logger.exception("Verification failed for invoice %s", invoice_id)
        invoice = db.get(Invoice, invoice_id)
        if invoice is None:
            raise
        invoice.status = "FAILED"
        invoice.error_message = "Verification stopped due to an internal error. Check the server log."
        db.commit()
        return invoice


def _run_agent_in_background(invoice_id: int) -> None:
    db = SessionLocal()
    try:
        _process_invoice(db, invoice_id)
    finally:
        db.close()


def create_and_process_invoice(
    db: Session,
    filename: str,
    content: bytes,
    background: bool = False,
    background_tasks: Optional[BackgroundTasks] = None,
) -> Invoice:
    ext = Path(filename).suffix.lower() or ".bin"
    file_hash = hashlib.sha256(content).hexdigest()
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest_path = settings.upload_path / safe_name
    dest_path.write_bytes(content)

    invoice = Invoice(
        filename=Path(filename).name,
        file_path=str(dest_path),
        file_type=ext.lstrip(".").upper(),
        file_hash=file_hash,
        status="PROCESSING",
    )
    try:
        db.add(invoice)
        db.commit()
    except Exception:
        db.rollback()
        dest_path.unlink(missing_ok=True)
        raise
    db.refresh(invoice)

    if background and background_tasks is not None:
        background_tasks.add_task(_run_agent_in_background, invoice.id)
        return invoice

    return _process_invoice(db, invoice.id)


@router.post("/upload", response_model=InvoiceDetailOut)
def upload_invoice(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    background: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    ext = Path(file.filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Supported formats: PDF, JPG, JPEG, PNG.",
        )
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 20 MB size limit.")
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    invoice = create_and_process_invoice(
        db=db,
        filename=file.filename,
        content=content,
        background=background,
        background_tasks=background_tasks,
    )
    return get_invoice_detail(invoice.id, db)


@router.get("", response_model=List[InvoiceSummaryOut])
def list_invoices(
    search: Optional[str] = None,
    decision: Optional[str] = None,
    status: Optional[str] = None,
    vendor: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(Invoice)
    if decision and decision != "ALL":
        q = q.filter(Invoice.decision == decision)
    if status and status != "ALL":
        q = q.filter(Invoice.status == status)
    if vendor:
        q = q.filter(Invoice.vendor_name.ilike(f"%{vendor}%"))
    if date_from:
        q = q.filter(Invoice.invoice_date >= date_from)
    if date_to:
        q = q.filter(Invoice.invoice_date <= date_to)
    if search:
        like = f"%{search}%"
        q = q.filter(
            (Invoice.invoice_number.ilike(like))
            | (Invoice.vendor_name.ilike(like))
            | (Invoice.po_number.ilike(like))
            | (Invoice.filename.ilike(like))
        )
    rows = q.order_by(Invoice.created_at.desc()).all()
    return [InvoiceSummaryOut.model_validate(r) for r in rows]


@router.get("/{invoice_id}", response_model=InvoiceDetailOut)
def get_invoice_detail(invoice_id: int, db: Session = Depends(get_db)):
    invoice = (
        db.query(Invoice)
        .options(
            joinedload(Invoice.line_items),
            joinedload(Invoice.extraction_results),
            joinedload(Invoice.verification_result),
            joinedload(Invoice.discrepancies),
            joinedload(Invoice.execution_logs),
            joinedload(Invoice.review_records),
        )
        .filter(Invoice.id == invoice_id)
        .first()
    )
    if not invoice:
        raise HTTPException(status_code=404, detail=f"Invoice #{invoice_id} not found.")
    return InvoiceDetailOut.model_validate(invoice)


@router.get("/{invoice_id}/file")
def get_invoice_file(invoice_id: int, db: Session = Depends(get_db)):
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    p = Path(invoice.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Uploaded file missing from storage.")
    media_map = {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
    }
    return FileResponse(
        path=str(p),
        media_type=media_map.get(p.suffix.lower(), "application/octet-stream"),
        filename=invoice.filename,
        content_disposition_type="inline",
    )


@router.get("/{invoice_id}/preview")
def get_invoice_preview_image(
    invoice_id: int,
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    """Render PDF page or image invoice as PNG so inline preview never shows a grey PDF frame."""
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    p = Path(invoice.file_path)
    if not p.exists() or p.stat().st_size == 0:
        raise HTTPException(status_code=404, detail="Uploaded document file is empty or missing.")

    ext = p.suffix.lower()
    if ext == ".pdf":
        try:
            doc = pymupdf.open(str(p))
            try:
                if doc.page_count == 0:
                    raise HTTPException(status_code=422, detail="PDF has zero pages.")
                page_idx = min(page - 1, doc.page_count - 1)
                pix = doc.load_page(page_idx).get_pixmap(dpi=160)
                png_bytes = pix.tobytes("png")
                return Response(content=png_bytes, media_type="image/png")
            finally:
                doc.close()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Unable to render PDF preview: {exc}")

    if ext in {".png", ".jpg", ".jpeg"}:
        try:
            with Image.open(str(p)) as img:
                buf = io.BytesIO()
                img.convert("RGB").save(buf, format="PNG")
                return Response(content=buf.getvalue(), media_type="image/png")
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Unable to render image preview: {exc}")

    raise HTTPException(status_code=415, detail=f"Preview unsupported for format '{ext}'.")
