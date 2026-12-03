import json
from pathlib import Path
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import PROJECT_ROOT
from app.database.session import get_db
from app.models.models import EvaluationResult

router = APIRouter(prefix="/api/evaluation", tags=["Evaluation"])

RESULTS_JSON_PATH = PROJECT_ROOT / "backend" / "evaluation" / "results.json"


@router.get("/latest")
def get_latest_evaluation(db: Session = Depends(get_db)):
    latest = (
        db.query(EvaluationResult)
        .order_by(EvaluationResult.created_at.desc())
        .first()
    )
    if latest:
        return {
            "id": latest.id,
            "run_name": latest.run_name,
            "dataset_size": latest.dataset_size,
            "accuracy_metrics": latest.accuracy_metrics,
            "workflow_metrics": latest.workflow_metrics,
            "operational_metrics": latest.operational_metrics,
            "per_case_results": latest.per_case_results,
            "environment_notes": latest.environment_notes,
            "created_at": latest.created_at.isoformat(),
        }

    if RESULTS_JSON_PATH.exists():
        return json.loads(RESULTS_JSON_PATH.read_text(encoding="utf-8"))

    return {
        "run_name": "Not yet executed",
        "dataset_size": 0,
        "accuracy_metrics": {},
        "workflow_metrics": {},
        "operational_metrics": {},
        "per_case_results": [],
        "environment_notes": "Run the automated evaluation pipeline to measure real metrics.",
    }


@router.post("/run")
def trigger_evaluation(db: Session = Depends(get_db)):
    from evaluation.run_evaluation import execute_evaluation_pipeline

    result_payload = execute_evaluation_pipeline(persist_db=db)
    return result_payload
