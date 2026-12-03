import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  Clock,
  RefreshCw,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import { api } from "../api/client";
import type { AgentExecutionLog, InvoiceDetail, InvoiceSummary } from "../types/api";
import { DecisionBadge } from "../components/StatusBadge";

const EIGHT_STAGES = [
  "Upload invoice",
  "Extract structured fields",
  "Validate information",
  "Retrieve matching PO",
  "Compare invoice and PO",
  "Recalculate financial values",
  "Combine results into a decision",
  "Generate report and escalate if needed",
];

interface AgentExecutionPageProps {
  invoiceId: number | null;
  onSelectInvoice: (id: number) => void;
  onViewResults: (id: number) => void;
}

export function AgentExecutionPage({
  invoiceId,
  onSelectInvoice,
  onViewResults,
}: AgentExecutionPageProps) {
  const [detail, setDetail] = useState<InvoiceDetail | null>(null);
  const [recentList, setRecentList] = useState<InvoiceSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let current = true;
    api.listInvoices().then((rows) => { if (current) setRecentList(rows); })
      .catch(() => { if (current) setRecentList([]); });
    return () => { current = false; };
  }, [invoiceId, reload]);

  useEffect(() => {
    setDetail(null);
    setError(null);
    if (!invoiceId) {
      return;
    }

    let cancelled = false;
    let timer: number | undefined;
    let failures = 0;

    const poll = async () => {
      try {
        const data = await api.getInvoiceDetail(invoiceId);
        if (cancelled) return;
        failures = 0;
        setDetail(data);
        if (data.status === "PROCESSING") {
          timer = window.setTimeout(poll, 350);
        }
      } catch {
        if (cancelled) return;
        failures += 1;
        if (failures < 3) {
          timer = window.setTimeout(poll, 750 * failures);
        } else {
          setError("Could not update the execution trace.");
        }
      }
    };

    poll();
    return () => {
      cancelled = true;
      if (timer) window.clearTimeout(timer);
    };
  }, [invoiceId, reload]);

  const logsByStage = new Map<string, AgentExecutionLog[]>();
  (detail?.execution_logs || []).forEach((log) => {
    const arr = logsByStage.get(log.stage_name) || [];
    arr.push(log);
    logsByStage.set(log.stage_name, arr);
  });

  const isRunning = detail?.status === "PROCESSING";
  const allWarnings = (detail?.execution_logs || []).flatMap((l) => l.warnings || []);

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div>
          <h1 className="workspace-title">
            Autonomous Agent Execution
          </h1>
          <p className="text-sm text-[#7C7E8C] mt-1">
            Step-by-step state machine trace, tool invocations, adaptive retries, and decision reasoning.
          </p>
        </div>

        <div className="flex min-w-0 flex-wrap items-center gap-3">
          <select
            aria-label="Select invoice to inspect"
            value={invoiceId ?? ""}
            onChange={(e) => e.target.value && onSelectInvoice(Number(e.target.value))}
            className="max-w-full rounded-lg border border-[#dce6df] bg-white px-3.5 py-2.5 text-sm text-[#19352c]"
          >
            <option value="">Select processed invoice...</option>
            {recentList.map((inv) => (
              <option key={inv.id} value={inv.id}>
                #{inv.id} — {inv.invoice_number || inv.filename} ({inv.decision || inv.status})
              </option>
            ))}
          </select>

          {detail && detail.status !== "PROCESSING" && (
            <button
              onClick={() => onViewResults(detail.id)}
              className="workspace-primary"
            >
              Full Results <ArrowRight className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="workspace-error flex items-center gap-3" role="alert">
          {error}
          <button type="button" className="font-bold underline" onClick={() => setReload((attempt) => attempt + 1)}>Retry</button>
        </div>
      )}
      {invoiceId && !detail && !error && (
        <p role="status" className="workspace-surface p-6 text-sm text-[#53685d]">Loading execution trace…</p>
      )}

      {!invoiceId && (
        <div className="bg-white rounded-2xl border border-[#EAECEF] p-14 text-center text-sm text-[#7C7E8C]">
          Select an invoice above or upload a new document to watch the 8-stage verification pipeline.
        </div>
      )}

      {detail && (
        <>
          <div className="workspace-surface flex flex-wrap items-center justify-between gap-4 p-4 sm:p-6">
            <div>
              <div className="text-xs font-semibold uppercase tracking-wider text-[#7C7E8C]">
                Invoice #{detail.id}
              </div>
              <div className="text-xl font-bold text-[#2B2E35] mt-1">
                {detail.invoice_number || detail.filename}
                {detail.vendor_name ? ` — ${detail.vendor_name}` : ""}
              </div>
              <div className="text-xs text-[#7C7E8C] mt-1.5">
                Engine:{" "}
                <span className="font-semibold text-[#2B2E35]">
                  {detail.extraction_method || "running"}
                </span>
                {detail.extraction_confidence != null &&
                  ` • Confidence ${(detail.extraction_confidence * 100).toFixed(0)}%`}
                {detail.processing_time_ms != null && ` • ${detail.processing_time_ms} ms`}
              </div>
            </div>
            <div>
              {isRunning ? (
                <span className="inline-flex items-center gap-2 rounded-full bg-[#EBFBF6] px-3.5 py-1.5 text-xs font-semibold text-[#008C68]">
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" /> Running Agent Tools...
                </span>
              ) : (
                <DecisionBadge decision={detail.decision} status={detail.status} />
              )}
            </div>
          </div>

          {/* Groww-inspired clean vertical stepper */}
          <div className="workspace-surface p-4 sm:p-7">
            <div className="mb-6 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-bold text-[#19352c]">Verification steps</h2>
              <p className="text-xs font-medium text-[#53685d]">{logsByStage.size} of {EIGHT_STAGES.length} stages recorded</p>
            </div>

            <div className="relative">
              {EIGHT_STAGES.map((stageName, idx) => {
                const logs = logsByStage.get(stageName) || [];
                const completed = logs.length > 0;
                const isActive =
                  isRunning && !completed && idx === detail.execution_logs.length;
                const hasWarning = logs.some(
                  (l) =>
                    l.status === "WARNING" ||
                    l.status === "RETRY" ||
                    l.status === "FAILED" ||
                    l.status === "ESCALATED"
                );
                const isLast = idx === EIGHT_STAGES.length - 1;

                return (
                  <div key={stageName} className="relative flex gap-4 pb-7 last:pb-0">
                    {!isLast && (
                      <div
                        className={`absolute left-[13px] top-7 bottom-0 w-[2px] ${
                          completed ? "bg-[#C6F1E3]" : "bg-[#EAECEF]"
                        }`}
                      />
                    )}

                    <div className="relative z-10 mt-0.5 shrink-0">
                      {completed ? (
                        hasWarning ? (
                          <div className="h-7 w-7 rounded-full bg-[#FFF8EB] border border-[#F59E0B] flex items-center justify-center text-[#B45309]">
                            <AlertTriangle className="h-3.5 w-3.5" />
                          </div>
                        ) : (
                          <div className="h-7 w-7 rounded-full bg-[#00B386] flex items-center justify-center text-white">
                            <Check className="h-4 w-4" />
                          </div>
                        )
                      ) : isActive ? (
                        <div className="h-7 w-7 rounded-full bg-[#FFF8EB] border-2 border-[#F59E0B] flex items-center justify-center text-[#B45309]">
                          <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                        </div>
                      ) : (
                        <div className="h-7 w-7 rounded-full bg-white border-2 border-[#D5DBE1] flex items-center justify-center text-[#9CA3AF]">
                          <Clock className="h-3.5 w-3.5" />
                        </div>
                      )}
                    </div>

                    <div className="flex-1 min-w-0 pt-0.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="text-sm font-bold text-[#2B2E35]">{stageName}</h3>
                        {logs[logs.length - 1] && (
                          <span className="text-xs text-[#7C7E8C] tabular-nums">
                            {logs[logs.length - 1].duration_ms} ms
                          </span>
                        )}
                      </div>

                      {logs.map((log) => (
                        <div
                          key={log.id}
                          className="mt-2 rounded-xl bg-[#FAFAFB] border border-[#EAECEF] p-3.5 space-y-1.5 text-xs"
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="inline-flex items-center gap-1 rounded-md bg-white border border-[#EAECEF] px-2 py-0.5 font-mono text-[11px] text-[#535862]">
                              <Wrench className="h-3 w-3 text-[#00B386]" /> {log.tool_called}()
                            </span>
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                                log.status === "SUCCESS"
                                  ? "bg-[#EBFBF6] text-[#008C68]"
                                  : log.status === "FAILED"
                                  ? "bg-[#FFF1EE] text-[#C94025]"
                                  : "bg-[#FFF8EB] text-[#B45309]"
                              }`}
                            >
                              {log.status}
                            </span>
                          </div>
                          <p className="text-[#2B2E35] leading-relaxed">{log.output_summary}</p>
                          <p className="text-[#7C7E8C]">Next: {log.reason_for_next_action}</p>
                        </div>
                      ))}

                      {!completed && (
                        <p className="text-xs text-[#9CA3AF] mt-1">
                          {isActive ? "Executing tool..." : "Waiting for previous stage"}
                        </p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {allWarnings.length > 0 && (
            <div className="rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] p-5 space-y-2">
              <div className="flex items-center gap-2 text-xs font-bold text-[#B45309] uppercase tracking-wider">
                <ShieldAlert className="h-4 w-4" /> Agent Warnings & Provenance
              </div>
              <ul className="list-disc list-inside text-xs text-[#92400E] space-y-1">
                {Array.from(new Set(allWarnings)).map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </div>
  );
}
