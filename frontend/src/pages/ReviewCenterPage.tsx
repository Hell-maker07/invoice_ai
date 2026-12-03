import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Eye,
  FileText,
  ShieldAlert,
} from "lucide-react";
import { api } from "../api/client";
import type { ReviewQueueEntry } from "../types/api";
import { DecisionBadge, SeverityBadge } from "../components/StatusBadge";

interface ReviewCenterPageProps {
  preferredInvoiceId: number | null;
  onViewResults: (invoiceId: number) => void;
  onResolved: () => void;
}

export function ReviewCenterPage({ preferredInvoiceId, onViewResults, onResolved }: ReviewCenterPageProps) {
  const [filter, setFilter] = useState<"PENDING" | "RESOLVED" | "ALL">(preferredInvoiceId ? "ALL" : "PENDING");
  const [entries, setEntries] = useState<ReviewQueueEntry[]>([]);
  const [selected, setSelected] = useState<ReviewQueueEntry | null>(null);
  const [showDocPreview, setShowDocPreview] = useState(false);
  const [previewError, setPreviewError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [reviewerName, setReviewerName] = useState("");
  const [reviewerDecision, setReviewerDecision] = useState("CONFIRMED_DISCREPANCY");
  const [decisionReason, setDecisionReason] = useState("");
  const [reviewerNotes, setReviewerNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    setLoading(true);
    setError(null);
    api
      .listReviews(filter)
      .then((rows) => {
        if (!current) return;
        setEntries(rows);
        setSelected((previous) =>
          rows.find((row) => row.review.id === previous?.review.id)
          ?? rows.find((row) => row.invoice?.id === preferredInvoiceId)
          ?? (filter === "ALL" && preferredInvoiceId ? null : rows[0])
          ?? null
        );
      })
      .catch(() => {
        if (!current) return;
        setEntries([]);
        setSelected(null);
        setError("Could not load the review queue.");
      })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [filter, preferredInvoiceId, reload]);

  useEffect(() => {
    setShowDocPreview(false);
    setPreviewError(false);
    setDecisionReason("");
    setReviewerNotes("");
    setReviewerDecision(
      selected?.review.original_agent_decision === "DISCREPANCY DETECTED"
        ? "CONFIRMED_DISCREPANCY"
        : "REQUEST_RESUBMISSION"
    );
  }, [selected?.review.id]);

  const handleResolve = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || submitting || loading) return;
    if (reviewerName.trim().length < 2) {
      setError("Enter the reviewer’s name.");
      return;
    }
    if (decisionReason.trim().length < 5) {
      setError("Please enter a decision reason (at least 5 characters) for the audit log.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      await api.resolveReview(selected.review.id, {
        reviewer_name: reviewerName.trim(),
        reviewer_decision: reviewerDecision,
        decision_reason: decisionReason.trim(),
        reviewer_notes: reviewerNotes.trim() || undefined,
      });
      setNotice("Review saved. The audit record includes the original agent decision.");
      setFilter("RESOLVED");
      setReload((attempt) => attempt + 1);
      onResolved();
    } catch (err: any) {
      setError(err.message || "Failed to record review decision");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div>
          <h1 className="workspace-title">Human review center</h1>
          <p className="text-sm text-[#7C7E8C] mt-1">
            Inspect escalated invoices, view rendered source documents, and record auditable manual decisions.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-[#EAECEF] bg-white p-1">
          {(["PENDING", "RESOLVED", "ALL"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              aria-pressed={filter === tab}
              disabled={submitting}
              onClick={() => { setNotice(null); setFilter(tab); }}
              className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filter === tab
                  ? "bg-[#17694f] text-white"
                  : "text-[#535862] hover:bg-slate-50 hover:text-[#2B2E35]"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div role="alert" className="workspace-error flex flex-wrap items-center gap-2">
          {error}
          {error === "Could not load the review queue." && (
            <button type="button" className="font-bold underline" onClick={() => setReload((attempt) => attempt + 1)}>Retry</button>
          )}
        </div>
      )}
      {notice && <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-950">{notice}</p>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Queue List */}
        <div className="workspace-surface overflow-hidden lg:col-span-4">
          <div className="px-5 py-4 border-b border-[#EAECEF] flex items-center justify-between">
            <span className="text-xs font-semibold text-[#7C7E8C] uppercase tracking-wider">
              Escalation Queue
            </span>
            <span className="text-xs font-semibold text-[#2B2E35] tabular-nums">
              {entries.length} {entries.length === 1 ? "case" : "cases"}
            </span>
          </div>

          {loading ? (
            <div className="p-6 text-sm text-[#7C7E8C]">Loading review queue...</div>
          ) : entries.length === 0 ? (
            <div className="p-12 text-center text-sm text-[#7C7E8C]">
              {filter === "ALL" ? "There are no review cases yet." : `There are no ${filter.toLowerCase()} cases.`}
            </div>
          ) : (
            <div className="divide-y divide-[#F1F3F5] max-h-[720px] overflow-y-auto">
              {entries.map((entry) => {
                const isSelected = selected?.review.id === entry.review.id;
                return (
                  <button
                    key={entry.review.id}
                    type="button"
                    aria-pressed={isSelected}
                    disabled={submitting}
                    onClick={() => { setError(null); setSelected(entry); }}
                    className={`w-full text-left px-5 py-4 transition-colors ${
                      isSelected
                        ? "bg-[#EBFBF6]/60 border-l-[3px] border-[#00B386]"
                        : "hover:bg-[#FAFAFB] border-l-[3px] border-transparent"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-[#2B2E35] truncate">
                        {entry.invoice?.invoice_number ||
                          entry.invoice?.filename ||
                          `Invoice #${entry.review.invoice_id}`}
                      </span>
                      <SeverityBadge severity={entry.severity} />
                    </div>
                    <div className="text-xs text-[#7C7E8C] mt-1.5 truncate">
                      {entry.invoice?.vendor_name || "Vendor Missing"}
                    </div>
                    <div className="mt-3 flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#2B2E35] tabular-nums">
                        {entry.invoice?.final_amount
                          ? `${entry.invoice.currency || ""} ${entry.invoice.final_amount}`
                          : "Amount N/A"}
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          entry.review.status === "RESOLVED"
                            ? "bg-[#EBFBF6] text-[#008C68]"
                            : "bg-[#FFF8EB] text-[#B45309]"
                        }`}
                      >
                        {entry.review.status}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Inspection Workspace */}
        <div className="min-w-0 space-y-6 lg:col-span-8">
          {loading || !selected ? (
            <div className="workspace-surface p-10 text-center text-sm text-[#53685d]">
              {loading ? "Loading review details…" : preferredInvoiceId && filter === "ALL"
                ? `There is no review case for invoice #${preferredInvoiceId}.`
                : "Select a case from the queue to inspect its evidence."}
            </div>
          ) : (
            <>
              {/* Case Header & Document Preview */}
              <div className="workspace-surface space-y-5 p-4 sm:p-6">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-2">
                    <div className="text-xs font-semibold uppercase tracking-wider text-[#7C7E8C]">
                      Case #{selected.review.id}
                    </div>
                    <h2 className="text-xl font-bold text-[#2B2E35]">
                      {selected.invoice?.invoice_number || selected.invoice?.filename}
                    </h2>
                    <div className="flex flex-wrap items-center gap-2.5">
                      <DecisionBadge decision={selected.review.original_agent_decision} />
                      <SeverityBadge severity={selected.severity} />
                      {selected.invoice?.vendor_name && (
                        <span className="text-xs text-[#7C7E8C]">
                          {selected.invoice.vendor_name}
                        </span>
                      )}
                    </div>
                  </div>

                  {selected.invoice && (
                    <div className="flex flex-wrap items-center gap-2.5">
                      <button
                        type="button"
                        onClick={() => {
                          setPreviewError(false);
                          setShowDocPreview((v) => !v);
                        }}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-3.5 py-2 text-xs font-semibold text-[#2B2E35] hover:bg-[#FAFAFB]"
                      >
                        <FileText className="h-3.5 w-3.5 text-[#00B386]" />
                        {showDocPreview ? "Hide Document" : "Preview Document"}
                      </button>
                      <button
                        type="button"
                        onClick={() => onViewResults(selected.invoice!.id)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#2B2E35] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#14532D]"
                      >
                        <Eye className="h-3.5 w-3.5" /> Full Report
                      </button>
                    </div>
                  )}
                </div>

                <div className="rounded-xl bg-[#FAFAFB] border border-[#EAECEF] p-4 space-y-2.5">
                  <div className="text-xs font-semibold uppercase tracking-wider text-[#7C7E8C]">
                    Why the Agent Escalated
                  </div>
                  <p className="text-sm text-[#2B2E35] leading-relaxed">
                    {selected.review.escalation_reason}
                  </p>
                  {selected.review.missing_fields.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 pt-1">
                      <span className="text-xs text-[#7C7E8C] mr-1">Missing fields:</span>
                      {selected.review.missing_fields.map((f) => (
                        <span
                          key={f}
                          className="rounded-md bg-[#FFF8EB] border border-[#FDE68A] px-2 py-0.5 text-xs font-mono text-[#B45309]"
                        >
                          {f}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                {showDocPreview && selected.invoice && (
                  <div className="rounded-xl border border-[#EAECEF] bg-[#FAFAFB] overflow-hidden">
                    <div className="px-4 py-2.5 border-b border-[#EAECEF] bg-white flex items-center justify-between text-xs">
                      <span className="font-medium text-[#535862]">
                        Rendered Document Preview ({selected.invoice.filename})
                      </span>
                      <a
                        href={`/api/invoices/${selected.invoice.id}/file`}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-semibold text-[#00B386] hover:underline"
                      >
                        Open Original File <ExternalLink className="h-3 w-3" />
                      </a>
                    </div>

                    {previewError ? (
                      <div className="p-8 text-center space-y-2">
                        <AlertCircle className="h-6 w-6 text-[#EB5B3C] mx-auto" />
                        <p className="text-sm font-medium text-[#2B2E35]">
                          Unable to render preview image
                        </p>
                        <p className="text-xs text-[#7C7E8C]">
                          This document may be corrupt or unreadable (which is why it was escalated).
                        </p>
                      </div>
                    ) : (
                      <div className="p-4 flex justify-center bg-[#F3F4F6] max-h-[520px] overflow-auto">
                        <img
                          alt={`Preview of ${selected.invoice.filename}`}
                          src={`/api/invoices/${selected.invoice.id}/preview?t=${selected.invoice.id}`}
                          onError={() => setPreviewError(true)}
                          className="max-w-full rounded-lg border border-[#EAECEF] bg-white shadow-sm"
                        />
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Findings & Evidence */}
              <div className="bg-white rounded-2xl border border-[#EAECEF] p-6 space-y-4">
                <h3 className="text-base font-bold text-[#2B2E35]">
                  Agent Findings & Evidence
                </h3>
                <div className="space-y-3">
                  {selected.discrepancies.length > 0 ? (
                    selected.discrepancies.map((d) => (
                      <div
                        key={d.id}
                        className="rounded-xl border border-[#FDE2DC] bg-[#FFF9F8] p-4 space-y-2.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-mono font-bold text-[#C94025]">
                            {d.discrepancy_type}
                          </span>
                          <SeverityBadge severity={d.severity} />
                        </div>
                        <p className="text-sm text-[#2B2E35]">{d.explanation}</p>
                        {(d.expected_value || d.actual_value) && (
                          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs tabular-nums">
                            <div className="rounded-lg bg-white px-3 py-2 border border-[#EAECEF]">
                              <span className="text-[#7C7E8C]">Expected:</span>{" "}
                              <span className="font-semibold text-[#008C68]">
                                {d.expected_value || "-"}
                              </span>
                            </div>
                            <div className="rounded-lg bg-white px-3 py-2 border border-[#EAECEF]">
                              <span className="text-[#7C7E8C]">Actual:</span>{" "}
                              <span className="font-semibold text-[#EB5B3C]">
                                {d.actual_value || "-"}
                              </span>
                            </div>
                            <div className="rounded-lg bg-white px-3 py-2 border border-[#EAECEF]">
                              <span className="text-[#7C7E8C]">Diff:</span>{" "}
                              <span className="font-mono font-semibold text-[#2B2E35]">
                                {d.difference || "-"}
                              </span>
                            </div>
                          </div>
                        )}
                        <p className="text-xs text-[#7C7E8C]">Evidence: {d.evidence}</p>
                      </div>
                    ))
                  ) : (
                    selected.review.evidence_summary.map((ev, i) => (
                      <div
                        key={i}
                        className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-4 space-y-1"
                      >
                        <div className="text-xs font-bold text-[#B45309]">
                          {ev.type || "Review Notice"}
                        </div>
                        <p className="text-sm text-[#2B2E35]">{ev.explanation}</p>
                        <p className="text-xs text-[#7C7E8C]">{ev.evidence}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>

              {/* Human Resolution Form / Audit Record */}
              <div className="bg-white rounded-2xl border border-[#EAECEF] p-6">
                {selected.review.status === "RESOLVED" ? (
                  <div className="space-y-4">
                    <div className="flex items-center gap-2 text-sm font-bold text-[#008C68]">
                      <CheckCircle2 className="h-5 w-5 text-[#00B386]" />
                      Audit Log — Resolved by {selected.review.reviewer_name}
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm bg-[#F6FBF9] border border-[#C6F1E3] rounded-xl p-4">
                      <div>
                        <div className="text-xs text-[#7C7E8C]">Manual Decision</div>
                        <div className="font-semibold text-[#2B2E35] mt-0.5">
                          {selected.review.reviewer_decision}
                        </div>
                      </div>
                      <div>
                        <div className="text-xs text-[#7C7E8C]">
                          Original Agent Decision (Preserved)
                        </div>
                        <div className="font-semibold text-[#2B2E35] mt-0.5">
                          {selected.review.original_agent_decision}
                        </div>
                      </div>
                      <div className="sm:col-span-2">
                        <div className="text-xs text-[#7C7E8C]">Decision Reason</div>
                        <div className="text-[#2B2E35] mt-0.5">
                          {selected.review.decision_reason}
                        </div>
                      </div>
                      {selected.review.reviewer_notes && (
                        <div className="sm:col-span-2">
                          <div className="text-xs text-[#7C7E8C]">Reviewer Notes</div>
                          <div className="text-[#535862] mt-0.5">
                            {selected.review.reviewer_notes}
                          </div>
                        </div>
                      )}
                      <div className="sm:col-span-2 text-xs text-[#7C7E8C]">
                        Reviewed at: {selected.review.reviewed_at}
                      </div>
                    </div>
                  </div>
                ) : (
                  <form onSubmit={handleResolve} className="space-y-4">
                    <div className="flex items-center gap-2 text-sm font-bold text-[#2B2E35]">
                      <ShieldAlert className="h-4 w-4 text-[#F59E0B]" />
                      Record Authorized Human Decision
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div>
                        <label htmlFor="reviewer-name" className="block text-xs font-semibold text-[#535862] mb-1.5">
                          Reviewer Name
                        </label>
                        <input
                          id="reviewer-name"
                          required
                          minLength={2}
                          maxLength={128}
                          value={reviewerName}
                          onChange={(e) => setReviewerName(e.target.value)}
                          className="w-full rounded-xl border border-[#EAECEF] bg-[#FAFAFB] px-3.5 py-2.5 text-sm focus:bg-white focus:border-[#00B386] focus:outline-none"
                        />
                      </div>
                      <div>
                        <label htmlFor="reviewer-decision" className="block text-xs font-semibold text-[#535862] mb-1.5">
                          Authorized Decision
                        </label>
                        <select
                          id="reviewer-decision"
                          value={reviewerDecision}
                          onChange={(e) => setReviewerDecision(e.target.value)}
                          className="w-full rounded-xl border border-[#EAECEF] bg-[#FAFAFB] px-3.5 py-2.5 text-sm focus:bg-white focus:border-[#00B386] focus:outline-none"
                        >
                          <option value="CONFIRMED_DISCREPANCY">
                            Confirm Discrepancy (Hold Payment)
                          </option>
                          <option value="REQUEST_RESUBMISSION">
                            Request Vendor Resubmission
                          </option>
                          <option value="APPROVED_EXCEPTION">
                            Approve Exception Manually
                          </option>
                          <option value="REJECTED_INVOICE">Reject Invoice</option>
                        </select>
                      </div>
                    </div>

                    <div>
                      <label htmlFor="decision-reason" className="block text-xs font-semibold text-[#535862] mb-1.5">
                        Mandatory Decision Reason *
                      </label>
                      <input
                        id="decision-reason"
                        required
                        minLength={5}
                        maxLength={2000}
                        placeholder="e.g., Confirmed overbilling against the purchase order."
                        value={decisionReason}
                        onChange={(e) => setDecisionReason(e.target.value)}
                        className="w-full rounded-xl border border-[#EAECEF] bg-[#FAFAFB] px-3.5 py-2.5 text-sm focus:bg-white focus:border-[#00B386] focus:outline-none"
                      />
                    </div>

                    <div>
                      <label htmlFor="reviewer-notes" className="block text-xs font-semibold text-[#535862] mb-1.5">
                        Reviewer Notes (Optional)
                      </label>
                      <textarea
                        id="reviewer-notes"
                        rows={2}
                        maxLength={2000}
                        value={reviewerNotes}
                        onChange={(e) => setReviewerNotes(e.target.value)}
                        className="w-full rounded-xl border border-[#EAECEF] bg-[#FAFAFB] px-3.5 py-2.5 text-sm focus:bg-white focus:border-[#00B386] focus:outline-none"
                      />
                    </div>

                    <button
                      disabled={submitting}
                      type="submit"
                      className="workspace-primary w-full"
                    >
                      {submitting ? "Recording Audit Log..." : "Submit Authorized Review Decision"}
                    </button>
                  </form>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
