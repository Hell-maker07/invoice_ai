import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { DecisionBadge } from "../components/StatusBadge";

const mockStats = {
  total_invoices: 3,
  verified_count: 1,
  discrepancy_count: 1,
  review_required_count: 1,
  pending_reviews_count: 2,
  avg_processing_time_ms: 145,
  verification_success_rate: 33.33,
  status_distribution: { VERIFIED: 1, "DISCREPANCY DETECTED": 1, "REVIEW REQUIRED": 1 },
  recent_invoices: [
    {
      id: 1,
      filename: "demo_clean.pdf",
      file_type: "PDF",
      invoice_number: "INV-2026-8801",
      invoice_date: "2026-11-20",
      vendor_name: "Apex Industrial Supplies Ltd.",
      po_number: "PO-2026-1001",
      currency: "USD",
      final_amount: "2997.00",
      status: "COMPLETED",
      decision: "VERIFIED",
      processing_time_ms: 120,
      extraction_method: "local_fallback_parser",
      extraction_confidence: 0.94,
      created_at: "2026-12-01T00:00:00Z",
    },
  ],
  processing_trends: [
    { date: "2026-12-01", verified: 1, discrepancy: 1, review_required: 1, total: 3 },
  ],
  total_pos: 6,
};

describe("InvoiceGuard AI Frontend", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.includes("/api/health")) {
          return Promise.resolve({
            ok: true,
            json: () =>
              Promise.resolve({
                status: "ok",
                app: "InvoiceGuard AI",
                gemini_configured: false,
                extraction_mode: "local_fallback_parser",
              }),
          });
        }
        if (url.includes("/api/dashboard/stats")) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(mockStats) });
        }
        if (url.includes("/api/demo/scenarios")) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
        }
        if (url.includes("/api/evaluation/latest")) {
          return Promise.resolve({
            ok: true,
            json: () =>
              Promise.resolve({
                run_name: "Test Eval",
                dataset_size: 24,
                accuracy_metrics: { classification_accuracy: 0.9583, f1_score: 0.96 },
                workflow_metrics: { avg_processing_time_ms: 110 },
                operational_metrics: { estimated_time_saved_minutes: 180 },
                per_case_results: [],
                environment_notes: "Test environment",
              }),
          });
        }
        return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
      })
    );
  });

  it("renders dashboard with persisted KPI metrics", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("Invoice overview")).toBeInTheDocument();
    });
    expect(screen.getByText("INV-2026-8801")).toBeInTheDocument();
    expect(screen.getByText("Local Fallback Active")).toBeInTheDocument();
  });

  it("navigates to Evaluation Metrics page", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getAllByText("Evaluation metrics").length).toBeGreaterThan(0);
    });
    fireEvent.click(screen.getAllByText("Evaluation metrics")[0]);
    await waitFor(() => {
      expect(screen.getByText("Evaluation Pipeline Metrics")).toBeInTheDocument();
      expect(screen.getByText("95.8%")).toBeInTheDocument();
    });
  });

  it("renders all three verification decision badges", () => {
    render(
      <div>
        <DecisionBadge decision="VERIFIED" />
        <DecisionBadge decision="DISCREPANCY DETECTED" />
        <DecisionBadge decision="REVIEW REQUIRED" />
      </div>
    );
    expect(screen.getByText("VERIFIED")).toBeInTheDocument();
    expect(screen.getByText("DISCREPANCY DETECTED")).toBeInTheDocument();
    expect(screen.getByText("REVIEW REQUIRED")).toBeInTheDocument();
  });
});
