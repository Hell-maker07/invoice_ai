import hashlib
import json
from decimal import Decimal
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from typing import Any, Dict, List, Optional
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.agent.orchestrator import InvoiceVerificationAgent
from app.config import settings
from app.database.seed import seed_purchase_orders
from app.database.session import Base
from app.models.models import EvaluationResult, HumanReviewRecord, Invoice
from evaluation.dataset_generator import generate_evaluation_dataset

RESULTS_PATH = Path(__file__).resolve().parent / "results.json"


def _values_match(gt_val: Any, ext_val: Any) -> bool:
    if gt_val is None and ext_val is None:
        return True
    if gt_val is None or ext_val is None:
        return False
    # Try numeric Decimal comparison first
    try:
        return abs(Decimal(str(gt_val)) - Decimal(str(ext_val))) <= Decimal("0.01")
    except Exception:
        return str(gt_val).strip().lower() == str(ext_val).strip().lower()


def execute_evaluation_pipeline(persist_db: Optional[Session] = None) -> Dict[str, Any]:
    with TemporaryDirectory() as tmp_dir:
        eval_root = Path(tmp_dir)
        cases = generate_evaluation_dataset(eval_root / "dataset")
        report_dir = eval_root / "reports"
        report_dir.mkdir()
        eval_db_path = eval_root / "eval.db"
        engine = create_engine(f"sqlite:///{eval_db_path}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=engine)
        EvalSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = EvalSession()

        try:
            seed_purchase_orders(db)

            per_case_results: List[Dict[str, Any]] = []
            field_matches = 0
            field_total = 0

            # Binary confusion matrix for Discrepancy Detection (Positive = DISCREPANCY DETECTED)
            tp = fp = tn = fn = 0
            classification_correct = 0
            human_interventions = 0
            failed_count = 0
            readable_reviews = 0
            automated_verified_count = 0
            latencies: List[int] = []

            for case in cases:
                file_path = Path(case["file_path"])
                content = file_path.read_bytes()
                inv = Invoice(
                    filename=file_path.name,
                    file_path=str(file_path),
                    file_type=file_path.suffix.lstrip(".").upper(),
                    file_hash=hashlib.sha256(content).hexdigest(),
                    status="PROCESSING",
                )
                db.add(inv)
                db.commit()
                db.refresh(inv)

                agent = InvoiceVerificationAgent(db, report_dir=report_dir)
                processed = agent.run(inv.id)
                latencies.append(processed.processing_time_ms or 0)

                if processed.status == "FAILED":
                    failed_count += 1
                if processed.decision == "VERIFIED":
                    automated_verified_count += 1

                reviews_for_case = (
                    db.query(HumanReviewRecord)
                    .filter(HumanReviewRecord.invoice_id == processed.id)
                    .count()
                )
                if reviews_for_case > 0:
                    human_interventions += 1
                    if case["readable"] and processed.status != "FAILED":
                        readable_reviews += 1

                # Field extraction accuracy on readable non-corrupt cases (skip low-contrast degraded OCR where unreadable is expected)
                case_field_acc = None
                if case["readable"]:
                    gt = case["ground_truth"]
                    extracted_map = {
                        "invoice_number": processed.invoice_number,
                        "invoice_date": processed.invoice_date,
                        "vendor_name": processed.vendor_name,
                        "po_number": processed.po_number,
                        "currency": processed.currency,
                        "subtotal": str(processed.subtotal) if processed.subtotal is not None else None,
                        "tax_amount": str(processed.tax_amount) if processed.tax_amount is not None else None,
                        "final_amount": str(processed.final_amount) if processed.final_amount is not None else None,
                    }
                    c_match = 0
                    c_tot = 0
                    for k, gt_v in gt.items():
                        c_tot += 1
                        if _values_match(gt_v, extracted_map.get(k)):
                            c_match += 1
                    field_matches += c_match
                    field_total += c_tot
                    case_field_acc = round(c_match / max(c_tot, 1), 3)

                exp_dec = case["expected_decision"]
                act_dec = processed.decision or "REVIEW REQUIRED"
                dec_match = exp_dec == act_dec
                if dec_match:
                    classification_correct += 1

                exp_is_disc = exp_dec == "DISCREPANCY DETECTED"
                act_is_disc = act_dec == "DISCREPANCY DETECTED"
                if exp_is_disc and act_is_disc:
                    tp += 1
                elif not exp_is_disc and act_is_disc:
                    fp += 1
                elif exp_is_disc and not act_is_disc:
                    fn += 1
                else:
                    tn += 1

                actual_types = sorted({d.discrepancy_type for d in processed.discrepancies})
                per_case_results.append(
                    {
                        "case_id": case["case_id"],
                        "scenario": case["scenario"],
                        "expected_decision": exp_dec,
                        "actual_decision": act_dec,
                        "decision_match": dec_match,
                        "expected_discrepancy_types": case["expected_discrepancy_types"],
                        "actual_discrepancy_types": actual_types,
                        "field_accuracy": case_field_acc,
                        "processing_time_ms": processed.processing_time_ms or 0,
                        "extraction_method": processed.extraction_method,
                        "extraction_confidence": processed.extraction_confidence,
                    }
                )

            n = len(cases)
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
            fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
            disc_acc = (tp + tn) / n if n else 0.0
            class_acc = classification_correct / n if n else 0.0
            field_acc = field_matches / field_total if field_total else 0.0

            avg_latency_ms = sum(latencies) / n if n else 0.0
            total_agent_minutes = sum(latencies) / 60000.0
            manual_min = settings.MANUAL_VERIFICATION_MINUTES
            assumed_review_savings = 0.60
            est_saved_min = round(
                (automated_verified_count + readable_reviews * assumed_review_savings)
                * manual_min - total_agent_minutes,
                2,
            )

            accuracy_metrics = {
                "field_extraction_accuracy": round(field_acc, 4),
                "discrepancy_detection_accuracy": round(disc_acc, 4),
                "precision": round(precision, 4),
                "recall": round(recall, 4),
                "f1_score": round(f1, 4),
                "classification_accuracy": round(class_acc, 4),
                "false_positive_rate": round(fpr, 4),
            }
            workflow_metrics = {
                "successful_automated_verification_rate": round(automated_verified_count / n, 4),
                "avg_processing_time_ms": round(avg_latency_ms, 2),
                "human_interventions_per_invoice": round(human_interventions / n, 4),
                "failed_processing_rate": round(failed_count / n, 4),
            }
            operational_metrics = {
                "manual_baseline_minutes_per_invoice": manual_min,
                "total_manual_baseline_minutes": round(n * manual_min, 2),
                "estimated_time_saved_minutes": est_saved_min,
            }
            env_notes = (
                f"Executed on {platform.system()} against {n} labelled synthetic cases in an isolated SQLite database. "
                f"Extraction mode: {'gemini_api' if settings.GEMINI_API_KEY.strip() else 'local_fallback_parser + Tesseract OCR'}. "
                "Field accuracy covers eight fields on readable cases. Workflow metrics count review cases created. "
                f"Time saved is modelled using {manual_min:g} manual minutes per invoice and an assumed "
                f"{assumed_review_savings:.0%} saving for readable reviews. Unscored and failed cases earn no manual-time saving. "
                "The dataset uses structured fixtures and does not measure real-world vendor invoice performance."
            )

            payload = {
                "run_name": f"Automated 24-Case Evaluation ({'Gemini' if settings.GEMINI_API_KEY.strip() else 'Local Fallback + OCR'})",
                "dataset_size": n,
                "accuracy_metrics": accuracy_metrics,
                "workflow_metrics": workflow_metrics,
                "operational_metrics": operational_metrics,
                "per_case_results": per_case_results,
                "environment_notes": env_notes,
            }

            if persist_db is not None:
                row = EvaluationResult(
                    run_name=payload["run_name"],
                    dataset_size=n,
                    accuracy_metrics=accuracy_metrics,
                    workflow_metrics=workflow_metrics,
                    operational_metrics=operational_metrics,
                    per_case_results=per_case_results,
                    environment_notes=env_notes,
                )
                persist_db.add(row)
                persist_db.commit()
                persist_db.refresh(row)
                payload["id"] = row.id
                payload["created_at"] = row.created_at.isoformat()

            return payload
        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    res = execute_evaluation_pipeline()
    RESULTS_PATH.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "per_case_results"}, indent=2))
    failed_cases = [c for c in res["per_case_results"] if not c["decision_match"]]
    if failed_cases:
        print("MISMATCHED CASES:")
        print(json.dumps(failed_cases, indent=2))
    else:
        print("ALL 24 CASES MATCHED EXPECTED DECISIONS!")
