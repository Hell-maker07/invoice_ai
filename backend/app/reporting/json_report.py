import json
from pathlib import Path
from typing import Any, Dict

from app.config import settings


def generate_json_report(
    invoice_id: int, report_payload: Dict[str, Any], report_dir: Path | None = None
) -> str:
    """Write structured verification report to JSON and return the file path."""
    report_dir = report_dir if report_dir is not None else settings.report_path
    filename = f"invoice_{invoice_id}_verification_report.json"
    out_path = report_dir / filename
    out_path.write_text(
        json.dumps(report_payload, indent=2, default=str),
        encoding="utf-8",
    )
    return str(out_path)
