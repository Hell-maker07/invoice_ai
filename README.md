# InvoiceGuard AI

InvoiceGuard AI verifies invoices against purchase orders. It accepts PDFs, scanned PDFs, JPGs and PNGs. The workflow extracts and validates invoice data, looks up the PO, compares items, recalculates amounts with Python Decimal, and records the evidence and decision.

| Outcome | What happens |
|---|---|
| Verified | The invoice passes the configured checks and the agent recommends approval. |
| Review required | An exception such as missing evidence, uncertain extraction or ambiguous PO matching goes to the review queue. |
| Discrepancy detected | The agent records confirmed mismatches and sends the invoice to the review queue. |

The Review Center records a reviewer’s decision and reason alongside the original recommendation. The app generates JSON and PDF reports. Payment execution is outside the workflow.

## Run locally

Install Python 3.11+, Node.js 20+, npm, and curl. Install Tesseract to use OCR on scanned PDFs and images.

- macOS: `brew install tesseract`
- Debian/Ubuntu: `sudo apt install tesseract-ocr`

From the extracted project directory, run these commands once:

```bash
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
```

Then start both services:

```bash
bash start.sh
```

Open [InvoiceGuard AI](http://localhost:5173). FastAPI serves [API documentation](http://localhost:8000/docs). Startup creates the SQLite database and seeds the example POs. Press Ctrl+C to stop both services.

The default extraction mode runs locally without an API key. For optional Gemini extraction, copy `.env.example` to `.env` and set `GEMINI_API_KEY` and `GEMINI_MODEL`. Gemini receives extracted invoice text when enabled. Store credentials only in your local `.env`.

The bundled app is configured for one-person local demonstration. It stores uploaded invoices, reports and audit history under `storage/`. Use the supplied synthetic documents for the demo.

## Demo the three outcomes

Open **New invoice** and run the built-in scenarios. Each run opens the Agent Execution timeline. The same example PDFs are in `backend/sample_data/` for manual upload.

| Scenario | Expected result | Evidence to show |
|---|---|---|
| Clean Invoice | Verified | PO-2026-1001 and the recalculated total of $2,997.00 |
| Discrepant Invoice | Discrepancy detected | PO-2026-3001 orders 15 chassis at $88.00 each. The invoice bills 18 at $96.00 each. |
| Uncertain Invoice | Review required | The invoice omits the PO number and two Meridian POs are possible matches. |

Open **Full Results** to inspect evidence and download reports. Open **Review Center** to resolve a pending case and record a decision reason. Download its report again to see the review record.

## Tests and evaluation

From the project directory:

```bash
(cd backend && .venv/bin/python -m pytest -q)
npm --prefix frontend test
npm --prefix frontend run build
(cd backend && .venv/bin/python -m evaluation.run_evaluation)
```

The evaluation uses a temporary database, dataset and report directory. It checks 24 labelled synthetic cases. Field accuracy covers eight fields on readable cases. The time-saved figure is modelled using the configured manual baseline, and the observed decision rates describe the synthetic dataset.

See the [demo script](docs/DEMO_SCRIPT.md), [architecture](docs/architecture.mmd), and [project report](docs/InvoiceGuard_AI_Project_Report.pdf).
