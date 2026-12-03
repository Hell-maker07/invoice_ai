import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Download,
  ExternalLink,
  FileJson,
  FileText,
  ShieldCheck,
} from "lucide-react";
import { api } from "../api/client";
import type { InvoiceDetail } from "../types/api";
import { DecisionBadge, SeverityBadge } from "../components/StatusBadge";

interface VerificationResultPageProps {
  invoiceId: number | null;
  onViewAgentTrace: (id: number) => void;
  onGoToReviews: () => void;
  onGoToHistory: () => void;
}

export function VerificationResultPage({
  invoiceId,
  onViewAgentTrace,
  onGoToReviews,
  onGoToHistory,
}: VerificationResultPageProps) {
  const [detail, setDetail] = useState<InvoiceDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showRawText, setShowRawText] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    if (!invoiceId) return;
    let current = true;
    let timer: number | undefined;
    setDetail(null);
    setError(null);
    setShowRawText(false);
    const load = async () => {
      try {
        const data = await api.getInvoiceDetail(invoiceId);
        if (!current) return;
        setDetail(data);
        if (data.status === "PROCESSING") timer = window.setTimeout(load, 600);
      } catch {
        if (current) setError("Could not load the verification result.");
      }
    };
    void load();
    return () => {
      current = false;
      window.clearTimeout(timer);
    };
  }, [invoiceId, reload]);

  if (!invoiceId) {
    return (
      <div className="workspace-surface p-10 text-center">
        <h1 className="workspace-title">Verification results</h1>
        <p className="my-4 text-sm text-[#53685d]">Select an invoice to inspect its decision, evidence and reports.</p>
        <button type="button" className="workspace-secondary" onClick={onGoToHistory}>Open invoice history</button>
      </div>
    );
  }

  if (error) {
    return <div className="workspace-error flex items-center gap-3" role="alert">
      {error}
      <button type="button" className="font-bold underline" onClick={() => {
        setError(null);
        setReload((attempt) => attempt + 1);
      }}>Retry</button>
    </div>;
  }
  if (!detail || detail.id !== invoiceId) {
    return <p className="workspace-surface p-6 text-sm text-[#53685d]" role="status">Loading verification results…</p>;
  }

  const ver = detail.verification_result;
  const recalc = ver?.recalculation_details || {};
  const comp = ver?.comparison_details;
  const totals = comp?.totals;
  const selectedExtraction = detail.extraction_results.find(
    (attempt) =>
      attempt.method === detail.extraction_method &&
      attempt.overall_confidence === detail.extraction_confidence
  );

  const bannerTone =
    detail.decision === "VERIFIED"
      ? "bg-[#EBFBF6] border-[#A7F3D0] text-[#065F46]"
      : detail.decision === "DISCREPANCY DETECTED"
      ? "bg-[#FFF1EE] border-[#FECACA] text-[#991B1B]"
      : "bg-[#FFF8EB] border-[#FDE68A] text-[#92400E]";

  return (
    <div className="space-y-8">
      {/* Header + Downloads */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="workspace-title break-words">
              {detail.invoice_number || detail.filename}
            </h1>
            <DecisionBadge decision={detail.decision} status={detail.status} />
          </div>
          <p className="text-sm text-[#7C7E8C] mt-1.5">
            Vendor: <span className="font-semibold text-[#2B2E35]">{detail.vendor_name || "Unknown"}</span> •
            PO Ref: <span className="font-mono">{detail.po_number || "Missing"}</span> •
            Processed in {detail.processing_time_ms ?? 0} ms
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => onViewAgentTrace(detail.id)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#EAECEF] bg-white px-3.5 py-2 text-xs font-semibold text-[#2B2E35] hover:bg-[#FAFAFB]"
          >
            <Bot className="h-4 w-4 text-[#00B386]" /> Agent Trace
          </button>
          <a
            href={`/api/invoices/${detail.id}/file`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#EAECEF] bg-white px-3.5 py-2 text-xs font-semibold text-[#2B2E35] hover:bg-[#FAFAFB]"
          >
            <ExternalLink className="h-4 w-4" /> Source Document
          </a>
          {ver?.report_json_path && <a
            href={`/api/invoices/${detail.id}/report/json`}
            download
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#EAECEF] bg-white px-3.5 py-2 text-xs font-semibold text-[#2B2E35] hover:bg-[#FAFAFB]"
          >
            <FileJson className="h-4 w-4" /> JSON Report
          </a>}
          {ver?.report_pdf_path && <a
            href={`/api/invoices/${detail.id}/report/pdf`}
            download
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#00B386] px-4 py-2 text-xs font-semibold text-white hover:bg-[#009E76]"
          >
            <Download className="h-4 w-4" /> Download PDF Report
          </a>}
        </div>
      </div>

      {/* Operational Recommendation Banner */}
      <div className={`rounded-2xl border p-6 ${bannerTone}`}>
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <div className="text-xs font-bold uppercase tracking-wider opacity-80">
              Can this invoice be safely approved?
            </div>
            <div className="text-base font-bold mt-0.5">
              {!detail.decision
                ? detail.status === "FAILED" ? "Verification failed" : "Verification in progress"
                : detail.decision === "VERIFIED"
                ? "YES — Recommended for Approval (Verification Passed)"
                : detail.decision === "DISCREPANCY DETECTED"
                ? "NO — Do Not Approve (Discrepancies Detected)"
                : "HOLD — Human Review Required Before Decision"}
            </div>
            <p className="text-sm mt-1 opacity-90">{ver?.summary || detail.error_message}</p>
          </div>
          {detail.review_records.length > 0 && (
            <button
              onClick={onGoToReviews}
              className="shrink-0 rounded-lg bg-white/90 border border-current px-3.5 py-2 text-xs font-semibold hover:bg-white"
            >
              Open in Review Center
            </button>
          )}
        </div>
      </div>

      {/* Provenance & Guardrails Strip */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Extraction Provenance</div>
          <div className="mt-2 text-sm font-bold text-slate-900">
            {selectedExtraction
              ? selectedExtraction.is_fallback ? "Local Deterministic Fallback" : "Google Gemini LLM Extraction"
              : "Extraction unavailable"}
          </div>
          <div className="text-xs text-slate-500 mt-1">
            Engine: <span className="font-mono text-slate-700">{detail.extraction_method}</span>
          </div>
          <div className="flex items-center justify-between mt-2 pt-2 border-t border-slate-100">
            <span className="text-xs text-slate-500">
              Confidence:{" "}
              <span className="font-semibold text-slate-800">
                {((detail.extraction_confidence || 0) * 100).toFixed(1)}%
              </span>
            </span>
            {selectedExtraction?.raw_text_snippet && (
              <button
                type="button"
                onClick={() => setShowRawText((v) => !v)}
                className="text-xs font-semibold text-[#14532D] hover:underline"
              >
                {showRawText ? "Hide Raw Text" : "Inspect Raw Text"}
              </button>
            )}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider">PO Match Status</div>
          <div className="mt-2 text-sm font-bold text-slate-900">
            {ver?.po_match_status || "NOT_APPLICABLE"}
          </div>
          <div className="text-xs text-slate-500 mt-1">
            {comp?.po_number
              ? `Matched ${comp.po_number} (${comp.po_vendor})`
              : "No unambiguous PO matched"}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Guardrail Flags</div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {(ver?.guardrail_flags || []).length === 0 ? (
              <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                <ShieldCheck className="h-4 w-4" /> All guardrails passed
              </span>
            ) : (
              ver?.guardrail_flags.map((f) => (
                <span
                  key={f}
                  className="rounded bg-amber-100 px-2 py-0.5 text-[11px] font-mono font-semibold text-amber-900"
                >
                  {f}
                </span>
              ))
            )}
          </div>
        </div>
      </div>

      {showRawText && selectedExtraction?.raw_text_snippet && (
        <div className="bg-slate-900 text-slate-100 rounded-xl p-5 text-xs font-mono whitespace-pre-wrap overflow-x-auto border border-slate-700">
          <div className="text-emerald-400 font-sans font-semibold mb-2">
            Raw Extracted Document Text (Input passed to {detail.extraction_method})
          </div>
          {selectedExtraction.raw_text_snippet}
        </div>
      )}

      {/* Discrepancy Evidence */}
      {detail.discrepancies.length > 0 && (
        <div className="bg-white rounded-xl border border-red-200 shadow-sm overflow-hidden">
          <div className="px-5 py-3.5 bg-red-50/70 border-b border-red-200 flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-red-700" />
            <h2 className="text-sm font-semibold text-red-900">
              Detected Discrepancies ({detail.discrepancies.length})
            </h2>
          </div>
          <div className="divide-y divide-slate-100">
            {detail.discrepancies.map((d) => (
              <div key={d.id} className="p-4 flex flex-col md:flex-row md:items-start justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={d.severity} />
                    <span className="text-xs font-mono font-semibold text-slate-800">
                      {d.discrepancy_type}
                    </span>
                    {d.field_name && (
                      <span className="text-xs text-slate-500">({d.field_name})</span>
                    )}
                  </div>
                  <p className="text-sm font-medium text-slate-900">{d.explanation}</p>
                  <p className="text-xs text-slate-500">Evidence: {d.evidence}</p>
                </div>
                <div className="shrink-0 bg-slate-50 rounded-lg border border-slate-200 px-3 py-2 text-xs space-y-0.5 tabular-nums min-w-[200px]">
                  <div>
                    <span className="text-slate-500">Expected:</span>{" "}
                    <span className="font-semibold text-emerald-700">{d.expected_value || "-"}</span>
                  </div>
                  <div>
                    <span className="text-slate-500">Actual:</span>{" "}
                    <span className="font-semibold text-red-700">{d.actual_value || "-"}</span>
                  </div>
                  {d.difference && (
                    <div>
                      <span className="text-slate-500">Diff:</span>{" "}
                      <span className="font-mono">{d.difference}</span>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Side-by-side Financial Calculation & Metadata */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">
            Extracted Invoice & Vendor Details
          </h2>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5 text-xs">
            {[
              ["Invoice Number", detail.invoice_number],
              ["Invoice Date", detail.invoice_date],
              ["Due Date", detail.due_date],
              ["PO Reference", detail.po_number],
              ["Vendor Name", detail.vendor_name],
              ["Vendor Tax ID", detail.vendor_tax_id],
              ["Vendor Address", detail.vendor_address],
              ["Currency", detail.currency],
            ].map(([k, v]) => (
              <div key={String(k)} className="border-b border-slate-100 pb-1.5">
                <dt className="text-slate-500">{k}</dt>
                <dd className="font-medium text-slate-900 mt-0.5">{v || <span className="text-amber-600">Missing</span>}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">
            Independent Decimal Financial Recalculation
          </h2>
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 text-left">
                <th className="py-2">Component</th>
                <th className="py-2 text-right">Invoice Stated</th>
                <th className="py-2 text-right">Recalculated</th>
                <th className="py-2 text-right">Diff</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums">
              <tr>
                <td className="py-2 font-medium text-slate-800">Subtotal</td>
                <td className="py-2 text-right">{recalc.extracted_subtotal ?? "-"}</td>
                <td className="py-2 text-right font-semibold">{recalc.recalculated_subtotal ?? "-"}</td>
                <td className="py-2 text-right">{recalc.subtotal_difference ?? "0.00"}</td>
              </tr>
              <tr>
                <td className="py-2 font-medium text-slate-800">Discount</td>
                <td className="py-2 text-right">{detail.discount ?? "0.00"}</td>
                <td className="py-2 text-right font-semibold">{recalc.invoice_discount ?? "0.00"}</td>
                <td className="py-2 text-right">-</td>
              </tr>
              <tr>
                <td className="py-2 font-medium text-slate-800">Tax</td>
                <td className="py-2 text-right">{recalc.extracted_tax ?? "-"}</td>
                <td className="py-2 text-right font-semibold">{recalc.recalculated_tax ?? "-"}</td>
                <td className="py-2 text-right">{recalc.tax_difference ?? "0.00"}</td>
              </tr>
              <tr className="bg-slate-50 font-bold">
                <td className="py-2.5 text-slate-900">Final Payable Total</td>
                <td className="py-2.5 text-right">{recalc.extracted_final_amount ?? "-"}</td>
                <td className="py-2.5 text-right text-[#14532D]">{recalc.recalculated_total ?? "-"}</td>
                <td className="py-2.5 text-right">{recalc.final_difference ?? "0.00"}</td>
              </tr>
            </tbody>
          </table>
          {recalc.tax_source && (
            <p className="text-[11px] text-slate-500 mt-2">Tax rule applied: {recalc.tax_source}</p>
          )}
        </div>
      </div>

      {/* Invoice vs PO Line Item Comparison */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200">
          <h2 className="text-sm font-semibold text-slate-900">
            Line Item Comparison (Invoice vs Purchase Order)
          </h2>
          {totals && (
            <dl className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-xs text-slate-600 tabular-nums">
              {[
                ["PO payable", totals.purchase_order],
                ["Invoice payable", totals.invoice],
                ["Invoice minus PO", totals.difference],
              ].map(([label, amount]) => (
                <div key={label} className="flex gap-1.5">
                  <dt>{label}</dt>
                  <dd className="font-semibold text-slate-900">{totals.currency} {amount}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5">SKU / Description</th>
                <th className="px-4 py-2.5 text-right">PO Qty</th>
                <th className="px-4 py-2.5 text-right">Inv Qty</th>
                <th className="px-4 py-2.5 text-right">PO Price</th>
                <th className="px-4 py-2.5 text-right">Inv Price</th>
                <th className="px-4 py-2.5 text-right">PO Total</th>
                <th className="px-4 py-2.5 text-right">Inv Total</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums">
              {(comp?.line_comparisons && comp.line_comparisons.length > 0
                ? comp.line_comparisons
                : detail.line_items.map((li) => ({
                    sku: li.sku,
                    description: li.description,
                    po_qty: "-",
                    inv_qty: li.quantity,
                    po_unit_price: "-",
                    inv_unit_price: li.unit_price,
                    po_line_total: "-",
                    inv_line_total: li.line_total,
                    status: "EXTRACTED_ONLY",
                  }))
              ).map((row, idx) => (
                <tr key={idx} className="hover:bg-slate-50/70">
                  <td className="px-4 py-2.5">
                    <div className="font-medium text-slate-900">{row.description}</div>
                    {row.sku && <div className="font-mono text-[11px] text-slate-500">{row.sku}</div>}
                  </td>
                  <td className="px-4 py-2.5 text-right">{row.po_qty ?? "-"}</td>
                  <td className="px-4 py-2.5 text-right font-medium">{row.inv_qty ?? "-"}</td>
                  <td className="px-4 py-2.5 text-right">{row.po_unit_price ?? "-"}</td>
                  <td className="px-4 py-2.5 text-right font-medium">{row.inv_unit_price ?? "-"}</td>
                  <td className="px-4 py-2.5 text-right">{row.po_line_total ?? "-"}</td>
                  <td className="px-4 py-2.5 text-right font-medium">{row.inv_line_total ?? "-"}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-semibold ${
                        row.status === "MATCHED"
                          ? "bg-emerald-50 text-emerald-700"
                          : row.status === "EXTRACTED_ONLY"
                          ? "bg-slate-100 text-slate-700"
                          : "bg-red-50 text-red-700"
                      }`}
                    >
                      {row.status === "MATCHED" && <CheckCircle2 className="h-3 w-3" />}
                      {row.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
