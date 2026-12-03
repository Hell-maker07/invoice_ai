import React, { useEffect, useState } from "react";
import { Download, Search } from "lucide-react";
import { api } from "../api/client";
import type { InvoiceSummary } from "../types/api";
import { DecisionBadge } from "../components/StatusBadge";
import type { NavPage } from "../components/TopNavbar";

interface HistoryPageProps {
  onSelectInvoice: (id: number, page: NavPage) => void;
}

export function HistoryPage({ onSelectInvoice }: HistoryPageProps) {
  const [invoices, setInvoices] = useState<InvoiceSummary[]>([]);
  const [search, setSearch] = useState("");
  const [decision, setDecision] = useState("ALL");
  const [vendor, setVendor] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let current = true;
    setLoading(true);
    setError(null);
    const timer = window.setTimeout(() => {
      api.listInvoices({ search, decision, vendor, date_from: dateFrom, date_to: dateTo })
        .then((rows) => { if (current) setInvoices(rows); })
        .catch(() => { if (current) setError("Could not load invoice history."); })
        .finally(() => { if (current) setLoading(false); });
    }, 180);
    return () => {
      current = false;
      window.clearTimeout(timer);
    };
  }, [search, decision, vendor, dateFrom, dateTo, reload]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="workspace-title">Invoice history</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Search, filter, inspect verification traces, and download PDF or JSON reports for every processed invoice.
        </p>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="relative">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            aria-label="Search invoices"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search invoice, PO, file..."
            className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-xs"
          />
        </div>
        <select
          aria-label="Filter by decision"
          value={decision}
          onChange={(e) => setDecision(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
        >
          <option value="ALL">All Decisions</option>
          <option value="VERIFIED">VERIFIED</option>
          <option value="DISCREPANCY DETECTED">DISCREPANCY DETECTED</option>
          <option value="REVIEW REQUIRED">REVIEW REQUIRED</option>
        </select>
        <input
          aria-label="Filter by vendor"
          value={vendor}
          onChange={(e) => setVendor(e.target.value)}
          placeholder="Filter vendor..."
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <input
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
          title="Invoice Date From"
        />
        <input
          type="date"
          value={dateTo}
          onChange={(e) => setDateTo(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
          title="Invoice Date To"
        />
      </div>

      <div className="workspace-surface overflow-hidden">
        {error ? (
          <div className="workspace-error m-4 flex items-center gap-3" role="alert">
            {error}
            <button type="button" className="font-bold underline" onClick={() => setReload((attempt) => attempt + 1)}>Retry</button>
          </div>
        ) : loading ? (
          <div className="p-8 text-sm text-slate-500">Loading history...</div>
        ) : invoices.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">No invoices match the selected filters.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Invoice # / File</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Vendor</th>
                  <th className="px-4 py-3">PO Ref</th>
                  <th className="px-4 py-3 text-right">Amount</th>
                  <th className="px-4 py-3">Decision</th>
                  <th className="px-4 py-3 text-right">Reports & Views</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono text-slate-500">#{inv.id}</td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{inv.invoice_number || inv.filename}</div>
                      <div className="text-[11px] text-slate-400">{inv.extraction_method}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{inv.invoice_date || "-"}</td>
                    <td className="px-4 py-3 text-slate-700">{inv.vendor_name || "Missing"}</td>
                    <td className="px-4 py-3 font-mono text-slate-600">{inv.po_number || "Missing"}</td>
                    <td className="px-4 py-3 text-right tabular-nums font-semibold">
                      {inv.final_amount ? `${inv.currency || ""} ${inv.final_amount}` : "-"}
                    </td>
                    <td className="px-4 py-3">
                      <DecisionBadge decision={inv.decision} status={inv.status} />
                    </td>
                    <td className="px-4 py-3 text-right space-x-2 whitespace-nowrap">
                      <button
                        onClick={() => onSelectInvoice(inv.id, "results")}
                        className="font-semibold text-[#14532D] hover:underline"
                      >
                        Details
                      </button>
                      <button
                        onClick={() => onSelectInvoice(inv.id, "agent")}
                        className="text-slate-600 hover:underline"
                      >
                        Trace
                      </button>
                      {inv.decision && <a
                        href={`/api/invoices/${inv.id}/report/pdf`}
                        download
                        className="inline-flex items-center gap-1 text-slate-700 hover:text-[#14532D]"
                        title="Download PDF Report"
                      >
                        <Download className="h-3.5 w-3.5" /> PDF
                      </a>}
                      {inv.decision && <a
                        href={`/api/invoices/${inv.id}/report/json`}
                        download
                        className="text-slate-500 hover:text-[#14532D]"
                      >
                        JSON
                      </a>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
