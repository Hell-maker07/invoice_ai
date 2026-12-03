import React, { useEffect, useState } from "react";
import { ArrowRight, FileText, LoaderCircle } from "lucide-react";
import { api } from "../api/client";
import type { DemoScenario } from "../types/api";
import { DecisionBadge } from "./StatusBadge";

interface DemoScenariosProps {
  onStartedExecution: (invoiceId: number) => void;
  disabled?: boolean;
  onBusyChange?: (busy: boolean) => void;
}

export function DemoScenarios({ onStartedExecution, disabled, onBusyChange }: DemoScenariosProps) {
  const [scenarios, setScenarios] = useState<DemoScenario[] | null>(null);
  const [active, setActive] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let current = true;
    api.getDemoScenarios().then((rows) => {
      if (current) setScenarios(rows);
    }).catch(() => {
      if (current) setError("Could not load the demo invoices.");
    });
    return () => { current = false; };
  }, [reload]);

  const run = async (scenario: DemoScenario) => {
    setError(null);
    setActive(scenario.key);
    onBusyChange?.(true);
    try {
      const detail = await api.runDemoScenario(scenario.key, true);
      onStartedExecution(detail.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start the demo.");
    } finally {
      setActive(null);
      onBusyChange?.(false);
    }
  };

  return (
    <section id="demo-invoices" aria-labelledby="demo-heading" className="space-y-4">
      <div>
        <h2 id="demo-heading" className="text-lg font-bold text-[#19352c]">Demo invoices</h2>
        <p className="mt-1 text-sm text-[#53685d]">Run a sample through the same workflow as an uploaded invoice.</p>
      </div>
      {error && <div role="alert" className="workspace-error flex flex-wrap items-center gap-2">
        {error}
        {scenarios === null && <button type="button" className="font-bold underline" onClick={() => {
          setError(null);
          setReload((attempt) => attempt + 1);
        }}>Retry</button>}
      </div>}
      {scenarios === null && !error && <p role="status" className="text-sm text-slate-600">Loading demo invoices…</p>}
      {scenarios?.length === 0 && <p className="text-sm text-slate-600">No demo invoices are available.</p>}
      <div className="grid gap-3 md:grid-cols-3">
        {scenarios?.map((scenario) => (
          <article key={scenario.key} className="workspace-surface flex min-w-0 flex-col gap-3 p-5">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="rounded-lg bg-[#eef5ef] p-2 text-[#17694f]"><FileText size={18} aria-hidden="true" /></div>
              <DecisionBadge decision={scenario.expected_decision} />
            </div>
            <h3 className="text-sm font-bold leading-snug text-[#19352c]">{scenario.title.split(" — ")[0]}</h3>
            <p className="grow text-xs leading-relaxed text-[#53685d]">{scenario.description}</p>
            <button type="button" className="workspace-secondary w-full justify-between !text-xs"
              disabled={disabled || active !== null} onClick={() => void run(scenario)}
              aria-label={`Run ${scenario.title.split(" — ")[0].toLowerCase()} demo`}>
              {active === scenario.key ? "Starting demo…" : "Run demo"}
              {active === scenario.key ? <LoaderCircle size={15} className="motion-safe:animate-spin" /> : <ArrowRight size={15} />}
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}
