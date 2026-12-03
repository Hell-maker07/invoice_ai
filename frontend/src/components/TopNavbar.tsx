import React, { useState } from "react";
import {
  Activity, BarChart3, ClipboardList, FileSearch, FileUp, History,
  Inbox, LayoutDashboard, Menu, ShieldCheck, Upload, X,
} from "lucide-react";

export type NavPage = "dashboard" | "upload" | "agent" | "results" | "reviews" | "pos" | "history" | "evaluation";

export const pageLabels: Record<NavPage, string> = {
  dashboard: "Overview",
  upload: "New invoice",
  agent: "Agent execution",
  results: "Results",
  reviews: "Review center",
  pos: "Purchase orders",
  history: "Invoice history",
  evaluation: "Evaluation metrics",
};

const navigation = [
  { id: "dashboard", icon: LayoutDashboard },
  { id: "upload", icon: FileUp },
  { id: "agent", icon: Activity },
  { id: "results", icon: FileSearch },
  { id: "reviews", icon: Inbox },
  { id: "history", icon: History },
  { id: "pos", icon: ClipboardList },
  { id: "evaluation", icon: BarChart3 },
] as const;

interface TopNavbarProps {
  activePage: NavPage;
  onNavigate: (page: NavPage) => void;
  pendingReviewsCount: number;
  extractionMode: string | null;
}

export function TopNavbar({ activePage, onNavigate, pendingReviewsCount, extractionMode }: TopNavbarProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const go = (page: NavPage) => {
    setMenuOpen(false);
    onNavigate(page);
  };

  const brand = (
    <button type="button" onClick={() => go("dashboard")} className="flex shrink-0 items-center gap-2.5 rounded-lg text-left">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-emerald-800 text-white shadow-sm">
        <ShieldCheck className="h-5 w-5" aria-hidden="true" />
      </span>
      <span className="text-[16px] font-bold tracking-tight text-[#17362d]">InvoiceGuard <span className="text-emerald-700">AI</span></span>
    </button>
  );

  return (
    <>
      <aside className="workspace-sidebar hidden lg:flex flex-col">
        <div className="px-5 py-6">{brand}</div>
        <nav aria-label="Main navigation" className="space-y-1 px-3.5">
          {navigation.map(({ id, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => go(id)}
              aria-current={activePage === id ? "page" : undefined}
              className="workspace-nav-link"
            >
              <Icon className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
              <span>{pageLabels[id]}</span>
              {id === "reviews" && pendingReviewsCount > 0 && (
                <span className="ml-auto rounded-md bg-amber-100 px-1.5 py-0.5 text-[11px] text-amber-950"
                  aria-label={`${pendingReviewsCount} pending`}>{pendingReviewsCount}</span>
              )}
            </button>
          ))}
        </nav>
      </aside>

      <header
        className="sticky top-0 z-30 border-b border-[#dde7e1] bg-white/95 backdrop-blur"
        onKeyDown={(event) => {
          if (event.key === "Escape" && menuOpen) {
            setMenuOpen(false);
            event.currentTarget.querySelector<HTMLButtonElement>("[aria-controls='mobile-navigation']")?.focus();
          }
        }}
      >
        <div className="workspace-width flex h-16 items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              aria-expanded={menuOpen}
              aria-controls="mobile-navigation"
              aria-label={menuOpen ? "Close menu" : "Open menu"}
              onClick={() => setMenuOpen((open) => !open)}
              className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-[#dde7e1] text-emerald-900 lg:hidden"
            >
              {menuOpen ? <X size={18} /> : <Menu size={18} />}
            </button>
            <div className="lg:hidden">{brand}</div>
            <div className="hidden text-[13px] font-semibold text-[#4c6258] lg:block">{pageLabels[activePage]}</div>
          </div>
          <div className="flex shrink-0 items-center gap-3">
            <div className="hidden items-center gap-2 text-xs font-medium text-[#4c6258] sm:flex">
              <span className={`h-2 w-2 rounded-full ${extractionMode ? "bg-emerald-600" : "bg-slate-400"}`} aria-hidden="true" />
              {extractionMode === "gemini_api" ? "Gemini API Active" : extractionMode ? "Local Fallback Active" : "Engine status unavailable"}
            </div>
            <button type="button" onClick={() => go("upload")} className="workspace-primary !min-h-9 !px-3">
              <Upload className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">Upload Invoice</span>
              <span className="sm:hidden">Upload</span>
            </button>
          </div>
        </div>
        {menuOpen && (
          <nav id="mobile-navigation" aria-label="Mobile navigation" className="grid grid-cols-2 gap-1 border-t border-[#dde7e1] bg-white p-3 lg:hidden">
            {navigation.map(({ id, icon: Icon }) => (
              <button type="button" key={id} onClick={() => go(id)}
                aria-current={activePage === id ? "page" : undefined} className="workspace-nav-link !gap-2 !px-2">
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{pageLabels[id]}</span>
                {id === "reviews" && pendingReviewsCount > 0 && (
                  <span className="ml-auto rounded bg-amber-100 px-1 text-xs text-amber-950">{pendingReviewsCount}</span>
                )}
              </button>
            ))}
          </nav>
        )}
      </header>
    </>
  );
}
