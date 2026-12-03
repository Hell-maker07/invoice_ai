import React, { useEffect, useState } from "react";
import { BarChart3, CheckCircle2, Play, RefreshCw, XCircle } from "lucide-react";
import { api } from "../api/client";
import type { EvaluationData } from "../types/api";
import { StatCard } from "../components/StatCard";

export function EvaluationPage() {
  const [data, setData] = useState<EvaluationData | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getLatestEvaluation().then(setData).catch((e) => setError(e.message));
  }, []);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await api.runEvaluation();
      setData(res);
    } catch (e: any) {
      setError(e.message || "Evaluation run failed");
    } finally {
      setRunning(false);
    }
  };

  const acc = data?.accuracy_metrics || {};
  const wf = data?.workflow_metrics || {};
  const op = data?.operational_metrics || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="workspace-title flex items-center gap-2">
            <BarChart3 className="h-6 w-6 text-[#14532D]" /> Evaluation Pipeline Metrics
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Results from the labelled synthetic dataset ({data?.dataset_size || 0} test cases).
          </p>
        </div>

        <button
          disabled={running}
          onClick={handleRun}
          className="workspace-primary self-start"
        >
          {running ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
          {running ? "Running 24-Case Evaluation..." : "Run Evaluation Pipeline"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          {error}
        </div>
      )}

      {data && data.dataset_size > 0 && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              title="Classification Accuracy"
              value={`${((acc.classification_accuracy || 0) * 100).toFixed(1)}%`}
              subtitle="Exact outcome match"
              icon={CheckCircle2}
              accent="green"
            />
            <StatCard
              title="Discrepancy F1 Score"
              value={`${((acc.f1_score || 0) * 100).toFixed(1)}%`}
              subtitle={`Precision ${((acc.precision || 0) * 100).toFixed(1)}% • Recall ${((acc.recall || 0) * 100).toFixed(1)}%`}
              icon={BarChart3}
              accent="forest"
            />
            <StatCard
              title="Field Extraction Accuracy"
              value={`${((acc.field_extraction_accuracy || 0) * 100).toFixed(1)}%`}
              subtitle={`False-positive rate ${((acc.false_positive_rate || 0) * 100).toFixed(1)}%`}
              icon={CheckCircle2}
              accent="forest"
            />
            <StatCard
              title="Est. Time Saved"
              value={`${op.estimated_time_saved_minutes ?? 0} min`}
              subtitle={`Modelled with a ${op.manual_baseline_minutes_per_invoice ?? 8.5}-minute manual baseline`}
              icon={BarChart3}
              accent="amber"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-2 text-xs">
              <h2 className="text-sm font-semibold text-slate-900 mb-2">Accuracy Metrics</h2>
              {Object.entries(acc).map(([k, v]) => (
                <div key={k} className="flex justify-between border-b border-slate-100 py-1.5">
                  <span className="text-slate-600">{k.replace(/_/g, " ")}</span>
                  <span className="font-mono font-semibold text-slate-900">
                    {typeof v === "number" ? (v <= 1 ? `${(v * 100).toFixed(2)}%` : v) : String(v)}
                  </span>
                </div>
              ))}
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-2 text-xs">
              <h2 className="text-sm font-semibold text-slate-900 mb-2">Workflow Metrics</h2>
              {Object.entries(wf).map(([k, v]) => (
                <div key={k} className="flex justify-between border-b border-slate-100 py-1.5">
                  <span className="text-slate-600">{k.replace(/_/g, " ")}</span>
                  <span className="font-mono font-semibold text-slate-900">{String(v)}</span>
                </div>
              ))}
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-2 text-xs">
              <h2 className="text-sm font-semibold text-slate-900 mb-2">Operational & Environment</h2>
              {Object.entries(op).map(([k, v]) => (
                <div key={k} className="flex justify-between border-b border-slate-100 py-1.5">
                  <span className="text-slate-600">{k.replace(/_/g, " ")}</span>
                  <span className="font-mono font-semibold text-slate-900">{String(v)}</span>
                </div>
              ))}
              <p className="text-slate-500 pt-2 leading-relaxed">{data.environment_notes}</p>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200">
              <h2 className="text-sm font-semibold text-slate-900">
                Test Case Breakdown ({data.per_case_results.length} scenarios)
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-2.5">Case ID</th>
                    <th className="px-4 py-2.5">Scenario</th>
                    <th className="px-4 py-2.5">Expected</th>
                    <th className="px-4 py-2.5">Actual</th>
                    <th className="px-4 py-2.5 text-right">Field Acc</th>
                    <th className="px-4 py-2.5 text-right">Latency</th>
                    <th className="px-4 py-2.5">Pass</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  {data.per_case_results.map((c: any) => (
                    <tr key={c.case_id} className="hover:bg-slate-50">
                      <td className="px-4 py-2 font-mono">{c.case_id}</td>
                      <td className="px-4 py-2 font-medium text-slate-900">{c.scenario}</td>
                      <td className="px-4 py-2">{c.expected_decision}</td>
                      <td className="px-4 py-2">{c.actual_decision}</td>
                      <td className="px-4 py-2 text-right">
                        {typeof c.field_accuracy === "number" ? `${(c.field_accuracy * 100).toFixed(0)}%` : "Not scored"}
                      </td>
                      <td className="px-4 py-2 text-right">{c.processing_time_ms} ms</td>
                      <td className="px-4 py-2">
                        {c.decision_match ? (
                          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                        ) : (
                          <XCircle className="h-4 w-4 text-red-600" />
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
