import React from "react";
import { AlertTriangle, CheckCircle2, Clock, ShieldAlert, XCircle } from "lucide-react";

export function DecisionBadge({ decision, status }: { decision: string | null | undefined; status?: string }) {
  if (!decision) {
    if (status === "FAILED") {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-red-50 px-3 py-1 text-xs font-semibold text-red-800">
          <XCircle className="h-3.5 w-3.5" aria-hidden="true" /> FAILED
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">
        <Clock className="h-3.5 w-3.5" aria-hidden="true" />
        PROCESSING
      </span>
    );
  }
  if (decision === "VERIFIED") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EBFBF6] px-3 py-1 text-xs font-semibold text-[#14634e]">
        <CheckCircle2 className="h-3.5 w-3.5 text-[#00B386]" />
        VERIFIED
      </span>
    );
  }
  if (decision === "DISCREPANCY DETECTED") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF1EE] px-3 py-1 text-xs font-semibold text-[#a43221]">
        <XCircle className="h-3.5 w-3.5 text-[#EB5B3C]" />
        DISCREPANCY DETECTED
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF8EB] px-3 py-1 text-xs font-semibold text-[#B45309]">
      <AlertTriangle className="h-3.5 w-3.5 text-[#F59E0B]" />
      REVIEW REQUIRED
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: string }) {
  const s = severity.toUpperCase();
  const styles: Record<string, string> = {
    CRITICAL: "bg-[#FFF1EE] text-[#C94025]",
    HIGH: "bg-[#FFF1EE] text-[#EB5B3C]",
    MEDIUM: "bg-[#FFF8EB] text-[#B45309]",
    LOW: "bg-slate-100 text-slate-600",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
        styles[s] || styles.MEDIUM
      }`}
    >
      <ShieldAlert className="h-3 w-3" />
      {s}
    </span>
  );
}
