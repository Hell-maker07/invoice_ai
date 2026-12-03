import React from "react";

interface StatCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ComponentType<{ className?: string }>;
  accent?: "forest" | "green" | "red" | "amber" | "slate";
}

export function StatCard({ title, value, subtitle, icon: Icon, accent = "forest" }: StatCardProps) {
  const accentStyles: Record<string, string> = {
    forest: "bg-[#EBFBF6] text-[#00B386]",
    green: "bg-[#EBFBF6] text-[#008C68]",
    red: "bg-[#FFF1EE] text-[#EB5B3C]",
    amber: "bg-[#FFF8EB] text-[#D97706]",
    slate: "bg-slate-100 text-slate-600",
  };

  return (
    <div className="bg-white rounded-2xl border border-[#EAECEF] p-6 transition-colors hover:border-[#D5DBE1]">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#7C7E8C] uppercase tracking-wider">{title}</p>
          <p className="mt-2.5 text-3xl font-bold text-[#2B2E35] tabular-nums tracking-tight">
            {value}
          </p>
          {subtitle && <p className="mt-1.5 text-xs text-[#7C7E8C]">{subtitle}</p>}
        </div>
        <div className={`p-3 rounded-xl ${accentStyles[accent]}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
    </div>
  );
}
