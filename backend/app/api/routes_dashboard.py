from collections import defaultdict
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import HumanReviewRecord, Invoice, PurchaseOrder
from app.schemas.api_schemas import DashboardStatsOut, InvoiceSummaryOut

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsOut)
def get_dashboard_stats(db: Session = Depends(get_db)):
    invoices = db.query(Invoice).order_by(Invoice.created_at.desc()).all()
    total = len(invoices)
    verified = sum(1 for i in invoices if i.decision == "VERIFIED")
    discrepancy = sum(1 for i in invoices if i.decision == "DISCREPANCY DETECTED")
    review_req = sum(1 for i in invoices if i.decision == "REVIEW REQUIRED")
    processing = sum(1 for i in invoices if i.status == "PROCESSING")

    pending_reviews = (
        db.query(HumanReviewRecord).filter(HumanReviewRecord.status == "PENDING").count()
    )

    times = [i.processing_time_ms for i in invoices if i.processing_time_ms is not None]
    avg_time = round(sum(times) / len(times), 2) if times else 0.0
    success_rate = round((verified / total) * 100.0, 2) if total else 0.0

    # Group by calendar date for real processing trends
    trends_map = defaultdict(lambda: {"verified": 0, "discrepancy": 0, "review_required": 0, "total": 0})
    for inv in invoices:
        day = inv.created_at.strftime("%Y-%m-%d") if inv.created_at else "unknown"
        trends_map[day]["total"] += 1
        if inv.decision == "VERIFIED":
            trends_map[day]["verified"] += 1
        elif inv.decision == "DISCREPANCY DETECTED":
            trends_map[day]["discrepancy"] += 1
        elif inv.decision == "REVIEW REQUIRED":
            trends_map[day]["review_required"] += 1

    trends = [
        {"date": k, **v} for k, v in sorted(trends_map.items())
    ]

    total_pos = db.query(PurchaseOrder).count()

    return DashboardStatsOut(
        total_invoices=total,
        verified_count=verified,
        discrepancy_count=discrepancy,
        review_required_count=review_req,
        pending_reviews_count=pending_reviews,
        avg_processing_time_ms=avg_time,
        verification_success_rate=success_rate,
        status_distribution={
            "VERIFIED": verified,
            "DISCREPANCY DETECTED": discrepancy,
            "REVIEW REQUIRED": review_req,
            "PROCESSING": processing,
        },
        recent_invoices=[InvoiceSummaryOut.model_validate(i) for i in invoices[:8]],
        processing_trends=trends,
        total_pos=total_pos,
    )
