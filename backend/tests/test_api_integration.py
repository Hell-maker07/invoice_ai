from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database.seed import seed_purchase_orders
from app.database.session import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "REPORT_DIR", str(tmp_path / "reports"))
    db_file = tmp_path / "api_test.db"
    engine = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    db = TestSession()
    seed_purchase_orders(db)
    db.close()

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
    engine.dispose()


def test_health_and_dashboard_endpoints(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    stats = client.get("/api/dashboard/stats")
    assert stats.status_code == 200
    assert stats.json()["total_pos"] >= 6


def test_demo_scenarios_reports_and_human_review_flow(client):
    # 1. Clean demo -> VERIFIED
    r1 = client.post("/api/demo/run/clean?background=false")
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["decision"] == "VERIFIED"

    # Inline file preview must not force download
    file_res = client.get(f"/api/invoices/{d1['id']}/file")
    assert file_res.status_code == 200
    assert file_res.headers.get("content-disposition", "").startswith("inline")

    # PNG rendered preview works reliably for PDFs
    preview_res = client.get(f"/api/invoices/{d1['id']}/preview")
    assert preview_res.status_code == 200
    assert preview_res.headers["content-type"] == "image/png"
    assert preview_res.content.startswith(b"\x89PNG")

    # PDF & JSON report download
    pdf_res = client.get(f"/api/invoices/{d1['id']}/report/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")

    json_res = client.get(f"/api/invoices/{d1['id']}/report/json")
    assert json_res.status_code == 200
    assert json_res.json()["decision"] == "VERIFIED"

    # 2. Discrepant demo -> DISCREPANCY DETECTED + Human Review created
    r2 = client.post("/api/demo/run/discrepant?background=false")
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["decision"] == "DISCREPANCY DETECTED"
    assert len(d2["review_records"]) == 1
    review_id = d2["review_records"][0]["id"]

    # Resolve review without overwriting original agent decision
    res_rev = client.post(
        f"/api/reviews/{review_id}/resolve",
        json={
            "reviewer_name": "Prof. Test Reviewer",
            "reviewer_decision": "CONFIRMED_DISCREPANCY",
            "decision_reason": "Verified overbilling against PO-2026-3001; requested credit note.",
            "reviewer_notes": "Hold payment.",
        },
    )
    assert res_rev.status_code == 200
    assert res_rev.json()["status"] == "RESOLVED"
    assert res_rev.json()["original_agent_decision"] == "DISCREPANCY DETECTED"

    repeated_resolution = client.post(
        f"/api/reviews/{review_id}/resolve",
        json={
            "reviewer_name": "Second Reviewer",
            "reviewer_decision": "APPROVED_EXCEPTION",
            "decision_reason": "This must not replace the recorded resolution.",
        },
    )
    assert repeated_resolution.status_code == 409

    inv_after = client.get(f"/api/invoices/{d2['id']}").json()
    assert inv_after["decision"] == "DISCREPANCY DETECTED"
    assert inv_after["status"] == "REVIEWED"
    reviewed_report = client.get(f"/api/invoices/{d2['id']}/report/json").json()
    assert reviewed_report["human_reviews"][0]["reviewer_name"] == "Prof. Test Reviewer"
    assert reviewed_report["human_reviews"][0]["decision_reason"] == res_rev.json()["decision_reason"]
    assert client.get(f"/api/invoices/{d2['id']}/report/pdf").content.startswith(b"%PDF")

    # 3. Uncertain demo -> REVIEW REQUIRED
    r3 = client.post("/api/demo/run/uncertain?background=false")
    assert r3.status_code == 200
    assert r3.json()["decision"] == "REVIEW REQUIRED"


def test_evaluation_leaves_live_report_intact(client):
    invoice = client.post("/api/demo/run/clean").json()
    report_url = f"/api/invoices/{invoice['id']}/report/json"
    original_report = client.get(report_url).content

    evaluation = client.post("/api/evaluation/run")
    assert evaluation.status_code == 200
    assert evaluation.json()["dataset_size"] == 24
    assert evaluation.json()["per_case_results"][-1]["field_accuracy"] is None
    assert client.get(report_url).content == original_report


def test_po_crud_endpoints(client):
    vendors = client.get("/api/vendors").json()
    assert len(vendors) >= 4
    vid = vendors[0]["id"]

    create_res = client.post(
        "/api/purchase-orders",
        json={
            "po_number": "PO-TEST-9001",
            "vendor_id": vid,
            "po_date": "2026-11-28",
            "currency": "USD",
            "tax_rate": "0.10",
            "discount_amount": "0.00",
            "items": [
                {
                    "sku": "SKU-TEST-1",
                    "description": "Test Widget",
                    "ordered_quantity": "5",
                    "unit_price": "20.00",
                }
            ],
        },
    )
    assert create_res.status_code == 201
    po = create_res.json()
    assert po["expected_total"] == "110.0000"

    del_res = client.delete(f"/api/purchase-orders/{po['id']}")
    assert del_res.status_code == 200
