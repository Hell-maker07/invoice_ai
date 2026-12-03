from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models.models import HumanReviewRecord, Invoice
from app.schemas.api_schemas import HumanReviewRecordOut, HumanReviewResolveRequest

router = APIRouter(prefix="/api/reviews", tags=["Human Review"])


@router.get("")
def list_reviews(status: Optional[str] = None, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    q = db.query(HumanReviewRecord).options(
        joinedload(HumanReviewRecord.invoice).joinedload(Invoice.discrepancies)
    )
    if status and status != "ALL":
        q = q.filter(HumanReviewRecord.status == status)
    rows = q.order_by(HumanReviewRecord.created_at.desc()).all()

    result = []
    for r in rows:
        inv = r.invoice
        discs = inv.discrepancies if inv else []
        max_sev = "MEDIUM"
        for sev in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
            if any(d.severity == sev for d in discs):
                max_sev = sev
                break
        result.append(
            {
                "review": HumanReviewRecordOut.model_validate(r).model_dump(mode="json"),
                "invoice": {
                    "id": inv.id,
                    "filename": inv.filename,
                    "invoice_number": inv.invoice_number,
                    "vendor_name": inv.vendor_name,
                    "po_number": inv.po_number,
                    "currency": inv.currency,
                    "final_amount": str(inv.final_amount) if inv.final_amount is not None else None,
                    "decision": inv.decision,
                    "status": inv.status,
                    "extraction_confidence": inv.extraction_confidence,
                    "created_at": inv.created_at.isoformat() if inv.created_at else None,
                }
                if inv
                else None,
                "severity": max_sev if discs else ("HIGH" if r.original_agent_decision == "DISCREPANCY DETECTED" else "MEDIUM"),
                "discrepancies": [
                    {
                        "id": d.id,
                        "discrepancy_type": d.discrepancy_type,
                        "severity": d.severity,
                        "expected_value": d.expected_value,
                        "actual_value": d.actual_value,
                        "difference": d.difference,
                        "evidence": d.evidence,
                        "explanation": d.explanation,
                    }
                    for d in discs
                ],
            }
        )
    return result


@router.post("/{review_id}/resolve", response_model=HumanReviewRecordOut)
def resolve_review(
    review_id: int,
    payload: HumanReviewResolveRequest,
    db: Session = Depends(get_db),
):
    result = db.execute(
        update(HumanReviewRecord)
        .where(HumanReviewRecord.id == review_id, HumanReviewRecord.status == "PENDING")
        .values(
            **payload.model_dump(),
            status="RESOLVED",
            reviewed_at=datetime.now(timezone.utc),
        )
    )
    review = db.get(HumanReviewRecord, review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review record not found.")
    if result.rowcount != 1:
        raise HTTPException(status_code=409, detail="This review has already been resolved.")

    review.invoice.status = "REVIEWED"
    db.commit()
    db.refresh(review)
    return HumanReviewRecordOut.model_validate(review)
