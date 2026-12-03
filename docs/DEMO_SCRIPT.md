# InvoiceGuard AI — Live Demonstration Script (3–5 Minutes)

## Pre-Demo Checklist

1. Start the application from the project root:
   ```bash
   bash start.sh
   ```
2. Open `http://localhost:5173` in Chrome/Safari.
3. Verify the navigation indicates the active extraction engine (`Gemini API Active` if `GEMINI_API_KEY` is set, or `Local Fallback Active` for offline deterministic demonstration).

---

## Step-by-Step Recording Sequence

### Segment 1: System Overview & Dashboard (0:00 – 0:45)
1. **Open Dashboard**: Point out the real-time KPI cards (`Invoices Processed`, `Verified`, `Discrepancies`, `Reviews Pending`, `Avg Latency`, `Verification Rate`) and status distribution populated directly from SQLite/PostgreSQL.
2. **Explain the operational question**: *"Can this invoice be safely approved?"* Emphasize that InvoiceGuard AI is an evidence-based verification and recommendation agent — it never silently initiates payments.
3. Briefly click **Purchase Orders** in the navigation to show the seeded authoritative PO records (`PO-2026-1001`, `PO-2026-3001`, `PO-2026-2001`, etc.) and explain how POs can be created, edited, or searched.

### Segment 2: Clean Invoice Upload & Live Autonomous Agent Execution (0:45 – 2:00)
1. Navigate to **New invoice**.
2. Drag-and-drop `backend/sample_data/demo_clean_verified.pdf` (or click **Run demo** on the Clean Demo card).
3. **Agent Execution View** opens immediately, displaying the **8-Stage State Machine Timeline**:
   - Stage 1: Upload invoice (`ingest_document`)
   - Stage 2: Extract structured fields (`extract_invoice()`)
   - Stage 3: Validate information (`validate_invoice()`)
   - Stage 4: Retrieve matching PO (`retrieve_purchase_order()`)
   - Stage 5: Compare invoice and PO (`compare_invoice_with_po()`)
   - Stage 6: Recalculate financial values (`recalculate_invoice()`)
   - Stage 7: Combine results into a decision (`classify_discrepancies()`)
   - Stage 8: Generate report (`generate_verification_report()`)
4. Click **Full Results** to inspect:
   - Operational banner: `VERIFIED — Recommended for Approval`
   - Extracted fields & provenance (extraction method + confidence score)
   - Side-by-side Invoice vs PO line-item table
   - Independent Python `Decimal` recalculation (`$2,775.00` subtotal, `$222.00` tax, `$2,997.00` total).

### Segment 3: Discrepancy Detection & Downloadable Report (2:00 – 3:15)
1. Return to **New invoice** and run `demo_discrepancy_detected.pdf` (or click **Run demo** on Discrepant Demo).
2. Watch the agent detect mismatches during `compare_invoice_with_po()` and `recalculate_invoice()`, route through `classify_discrepancies()`, and call `request_human_review()`.
3. On **Verification Results**, point out:
   - Decision: `DISCREPANCY DETECTED` (`NO — Do Not Approve`)
   - Evidence cards showing `QUANTITY_MISMATCH` (`18` billed vs `15` ordered on `SKU-VPC-01`) and `UNIT_PRICE_MISMATCH` (`$96.00` billed vs `$88.00` PO price).
4. Click **Download PDF Report** and open the generated ReportLab PDF to show the complete decision banner, financial breakdown, discrepancy evidence, and 8-step execution trace. Also mention **JSON Report** download.

### Segment 4: Ambiguity Guardrail & Human-in-the-Loop Review Workflow (3:15 – 4:15)
1. Run the **Uncertain Invoice** scenario (`demo_uncertain_review.pdf`, which omits the PO number for `Meridian Office Logistics`).
2. Show in the **Agent Execution View** how the agent adapts: initial `retrieve_purchase_order()` finds no PO ref, so the agent executes a safe alternative lookup, detects **2 candidate POs** (`PO-2026-4001` and `PO-2026-4002`), refuses to guess (`AMBIGUOUS`), and escalates to `REVIEW REQUIRED`.
3. Open **Human Review Center**:
   - Inspect the pending queue, view the original source document inline alongside agent evidence.
   - Enter Reviewer Name, select an authorized decision (e.g., `Confirm Discrepancy` or `Request Vendor Resubmission`), enter a mandatory **Decision Reason**, and submit.
   - Switch to the **RESOLVED** tab to show the immutable audit log: both `Original Agent Decision` and `Reviewer Decision` + timestamp are preserved without overwriting the agent's original finding.

### Segment 5: Automated Evaluation Framework (4:15 – 4:45)
1. Open **Evaluation metrics** in the navigation.
2. Click **Run Evaluation Pipeline** (or review the latest measured run against the 24-case labelled synthetic dataset).
3. Highlight the real measured accuracy, precision/recall/F1, workflow latency, and per-case breakdown across normal, discrepancy, OCR, duplicate, and corrupt-file scenarios.
