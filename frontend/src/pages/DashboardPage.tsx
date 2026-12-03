import React, { useEffect, useState } from "react";
import { ArrowDown, ArrowRight, CheckCircle2, FileText, Inbox, TriangleAlert, Upload } from "lucide-react";
import { api } from "../api/client";
import type { DashboardStats } from "../types/api";
import { DemoScenarios } from "../components/DemoScenarios";
import { DecisionBadge } from "../components/StatusBadge";
import type { NavPage } from "../components/TopNavbar";

interface DashboardPageProps {
  onNavigate: (page: NavPage) => void;
  onSelectInvoice: (id: number, page?: NavPage) => void;
}

export function DashboardPage({ onNavigate, onSelectInvoice }: DashboardPageProps) {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let current = true;
    api.getDashboardStats()
      .then((data) => { if (current) setStats(data); })
      .catch(() => { if (current) setError("Could not load invoice activity. Check that the API is running."); });
    return () => { current = false; };
  }, [reload]);

  const metrics = [
    { label: "Invoices received", value: stats?.total_invoices, icon: FileText, color: "bg-[#edf6ef] text-[#17694f]", page: "history" },
    { label: "Verified", value: stats?.verified_count, icon: CheckCircle2, color: "bg-emerald-50 text-emerald-800", page: null },
    { label: "Discrepancies", value: stats?.discrepancy_count, icon: TriangleAlert, color: "bg-red-50 text-red-800", page: null },
    { label: "Pending reviews", value: stats?.pending_reviews_count, icon: Inbox, color: "bg-amber-50 text-amber-900", page: "reviews" },
  ] as const;
  const outcomes = [
    { label: "Verified", key: "VERIFIED", color: "bg-emerald-600" },
    { label: "Discrepancy", key: "DISCREPANCY DETECTED", color: "bg-red-600" },
    { label: "Review required", key: "REVIEW REQUIRED", color: "bg-amber-500" },
  ];
  const decisionCount = outcomes.reduce((sum, outcome) => sum + (stats?.status_distribution[outcome.key] ?? 0), 0);

  return (
    <div className="space-y-6">
      <section className="overview-hero relative isolate overflow-hidden rounded-[22px] px-5 py-7 text-white sm:px-8 sm:py-9">
        <div className="relative flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
          <div>
            <h1 className="text-3xl font-bold leading-tight tracking-tight sm:text-[40px]">Invoice overview</h1>
            <p className="mt-2 max-w-lg text-sm leading-relaxed text-[#d2eae0] sm:text-base">
              Verify invoices against purchase orders and review the evidence behind each decision.
            </p>
            <div className="mt-5 flex flex-wrap gap-2">
              <button type="button" onClick={() => onNavigate("upload")}
                className="workspace-secondary !border-transparent !text-[#174436]">
                <Upload size={16} aria-hidden="true" /> Verify an invoice
              </button>
              <button type="button" onClick={() => document.getElementById("demo-invoices")?.scrollIntoView()}
                className="inline-flex min-h-10 items-center gap-2 rounded-lg px-3 text-sm font-semibold text-white hover:bg-white/10 focus-visible:outline-white">
                Try a demo <ArrowDown size={15} aria-hidden="true" />
              </button>
            </div>
          </div>
          {stats && (
            <button type="button" onClick={() => onNavigate("pos")}
              className="hidden shrink-0 items-center gap-3 rounded-xl border border-white/20 bg-white/10 px-4 py-3 text-sm font-medium hover:bg-white/15 lg:flex">
              <span className="text-lg font-bold tabular-nums">{stats.total_pos}</span>
              Purchase orders <ArrowRight size={16} aria-hidden="true" />
            </button>
          )}
        </div>
      </section>

      {error && <div className="workspace-error flex flex-wrap items-center gap-2" role="alert">
        {error}
        <button type="button" className="font-bold underline" onClick={() => {
          setError(null);
          setReload((attempt) => attempt + 1);
        }}>Retry</button>
      </div>}
      <section aria-label="Invoice metrics" aria-busy={stats === null && !error}
        className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {metrics.map(({ label, value, icon: Icon, color, page }) => {
          const content = <>
            <span>
              <span className="block text-xs font-medium text-[#53685d] sm:text-sm">{label}</span>
              <span className="mt-1.5 block text-[27px] font-bold leading-none tracking-tight text-[#19352c] tabular-nums">{value ?? "—"}</span>
            </span>
            <span className={`hidden shrink-0 rounded-lg p-2.5 min-[360px]:inline-flex ${color}`}>
              <Icon size={17} aria-hidden="true" />
            </span>
          </>;
          const className = "workspace-surface flex min-w-0 items-start justify-between gap-2 p-3.5 text-left sm:p-5";
          return page ? (
            <button type="button" className={`${className} hover:border-[#7bb39d] hover:bg-[#f7fbf8]`} key={label}
              onClick={() => onNavigate(page)}>{content}</button>
          ) : <div className={className} key={label}>{content}</div>;
        })}
      </section>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.8fr)_minmax(260px,1fr)]">
        <section className="workspace-surface overflow-hidden" aria-labelledby="recent-heading">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e4ece6] px-5 py-4">
            <h2 id="recent-heading" className="text-base font-bold text-[#19352c]">Recent invoices</h2>
            <button type="button" onClick={() => onNavigate("history")} className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#17694f] hover:underline">
              View history <ArrowRight size={14} aria-hidden="true" />
            </button>
          </div>
          {!stats || !stats.recent_invoices.length ? (
            <div className="grid min-h-[182px] place-items-center px-5 py-7 text-center">
              <div className="space-y-2">
                <FileText size={25} className="mx-auto text-[#45836c]" aria-hidden="true" />
                <p className="text-sm font-semibold text-[#19352c]">{stats ? "No invoices yet" : error ? "Activity unavailable" : "Loading activity…"}</p>
                {stats && <p className="text-xs text-[#53685d]">Upload an invoice or try a sample to see results here.</p>}
              </div>
            </div>
          ) : (
            <ul className="divide-y divide-[#edf2ee]">
              {stats.recent_invoices.slice(0, 5).map((invoice) => (
                <li key={invoice.id}>
                  <button type="button" onClick={() => onSelectInvoice(invoice.id, invoice.status === "PROCESSING" ? "agent" : "results")}
                    className="flex w-full min-w-0 flex-wrap items-center justify-between gap-2 px-4 py-3.5 text-left hover:bg-[#f7faf7] sm:px-5">
                    <span className="flex min-w-0 flex-1 items-center gap-3">
                      <FileText size={17} className="hidden shrink-0 text-[#45836c] sm:block" aria-hidden="true" />
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-semibold text-[#19352c]">{invoice.invoice_number || invoice.filename}</span>
                        <span className="block truncate text-xs text-[#53685d]">{invoice.vendor_name || "Vendor unavailable"}</span>
                      </span>
                    </span>
                    <span className="flex items-center gap-2">
                      {invoice.final_amount !== null && (
                        <span className="hidden text-xs font-semibold text-[#19352c] tabular-nums md:block">{invoice.currency} {invoice.final_amount}</span>
                      )}
                      <DecisionBadge decision={invoice.decision} status={invoice.status} />
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="workspace-surface p-5" aria-labelledby="outcomes-heading">
          <h2 id="outcomes-heading" className="text-base font-bold text-[#19352c]">Decision mix</h2>
          <div className="mt-4 flex h-2.5 overflow-hidden rounded-full bg-[#edf3ee]" aria-hidden="true">
            {outcomes.map((outcome) => <div key={outcome.key} className={outcome.color}
              style={{ width: decisionCount ? `${((stats?.status_distribution[outcome.key] ?? 0) / decisionCount) * 100}%` : "0%" }} />)}
          </div>
          <ul className="mt-4 space-y-2.5">
            {outcomes.map((outcome) => (
              <li key={outcome.key} className="flex items-center gap-2.5 text-sm text-[#53685d]">
                <span aria-hidden="true" className={`h-2 w-2 rounded-full ${outcome.color}`} />
                {outcome.label}
                <span className="ml-auto font-semibold text-[#19352c] tabular-nums">{stats?.status_distribution[outcome.key] ?? (stats ? 0 : "—")}</span>
              </li>
            ))}
          </ul>
          <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-[#e4ece6] pt-3 text-xs text-[#53685d]">
            <div><dt>Mean latency</dt><dd className="mt-1 font-semibold text-[#19352c]">{decisionCount && stats ? `${Math.round(stats.avg_processing_time_ms)} ms` : "—"}</dd></div>
            <div><dt>Verification rate</dt><dd className="mt-1 font-semibold text-[#19352c]">{decisionCount && stats ? `${stats.verification_success_rate.toFixed(1)}%` : "—"}</dd></div>
          </dl>
          {stats && stats.processing_trends.length > 0 && (
            <details className="mt-4 border-t border-[#e4ece6] pt-3 text-xs text-[#53685d]">
              <summary className="cursor-pointer font-semibold text-[#17694f]">Daily activity</summary>
              <table className="mt-3 w-full table-auto text-left tabular-nums">
                <thead>
                  <tr>
                    <th scope="col" className="pb-2">Date</th>
                    <th scope="col" className="pb-2 text-right">Total</th>
                    <th scope="col" className="pb-2 text-right">Verified</th>
                    <th scope="col" className="pb-2 text-right">Issues</th>
                    <th scope="col" className="pb-2 text-right">Review</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#edf2ee]">
                  {stats.processing_trends.map((day) => (
                    <tr key={day.date}>
                      <td className="py-2">{day.date}</td>
                      <td className="text-right">{day.total}</td>
                      <td className="text-right">{day.verified}</td>
                      <td className="text-right">{day.discrepancy}</td>
                      <td className="text-right">{day.review_required}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          )}
        </section>
      </div>
      <DemoScenarios onStartedExecution={(id) => onSelectInvoice(id, "agent")} />
    </div>
  );
}
