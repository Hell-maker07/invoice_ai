import React from "react";
import {
  Activity,
  BarChart3,
  CheckSquare,
  FileCheck2,
  FileSpreadsheet,
  History,
  LayoutDashboard,
  ShieldCheck,
  UploadCloud,
} from "lucide-react";

export type NavPage =
  | "dashboard"
  | "upload"
  | "agent"
  | "results"
  | "reviews"
  | "pos"
  | "history"
  | "evaluation";

interface SidebarProps {
  activePage: NavPage;
  onNavigate: (page: NavPage) => void;
  pendingReviewsCount: number;
  extractionMode: string;
}

export function Sidebar({
  activePage,
  onNavigate,
  pendingReviewsCount,
  extractionMode,
}: SidebarProps) {
  const navItems: Array<{
    id: NavPage;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    badge?: number;
  }> = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "upload", label: "Upload & Demo", icon: UploadCloud },
    { id: "agent", label: "Agent Execution", icon: Activity },
    { id: "results", label: "Verification Results", icon: FileCheck2 },
    { id: "reviews", label: "Human Review Center", icon: CheckSquare, badge: pendingReviewsCount },
    { id: "pos", label: "Purchase Orders", icon: FileSpreadsheet },
    { id: "history", label: "Invoice History", icon: History },
    { id: "evaluation", label: "Evaluation Metrics", icon: BarChart3 },
  ];

  return (
    <aside className="w-64 shrink-0 bg-white border-r border-slate-200 flex flex-col min-h-screen">
      <div className="px-5 py-5 border-b border-slate-200 flex items-center gap-3">
        <div className="h-9 w-9 rounded-lg bg-[#14532D] flex items-center justify-center text-white shadow-sm">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div>
          <div className="text-sm font-bold tracking-tight text-slate-900">InvoiceGuard AI</div>
          <div className="text-[11px] font-medium text-slate-500">Autonomous AP Verification</div>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                active
                  ? "bg-[#14532D] text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Icon className="h-4 w-4" />
                {item.label}
              </span>
              {item.badge !== undefined && item.badge > 0 && (
                <span
                  className={`px-2 py-0.5 text-[11px] font-semibold rounded-full ${
                    active ? "bg-amber-400 text-slate-900" : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-200 bg-slate-50/70">
        <div className="text-[11px] uppercase tracking-wider font-semibold text-slate-400 mb-1">
          Extraction Engine
        </div>
        <div className="flex items-center gap-2 text-xs font-medium text-slate-700">
          <span
            className={`h-2 w-2 rounded-full ${
              extractionMode === "gemini_api" ? "bg-emerald-500" : "bg-amber-500"
            }`}
          />
          {extractionMode === "gemini_api" ? "Gemini API Active" : "Local Fallback Active"}
        </div>
        <div className="text-[11px] text-slate-500 mt-1">
          Deterministic Decimal Verification
        </div>
      </div>
    </aside>
  );
}
