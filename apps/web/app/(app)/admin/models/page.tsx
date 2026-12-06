"use client";

import { useApi } from "@/hooks/useApi";
import { Badge, ErrorState, PageHeader, Skeleton } from "@/components/ui/States";

interface Models {
  active: { name: string; version: string; kind: string; dim: number | null }[];
  health: Record<string, { ok: boolean; ms?: number; engine?: string; error?: string }>;
  registered: { id: number; name: string; version: string; kind: string; is_active: boolean; metrics: Record<string, unknown> | null; notes: string | null; created_at: string }[];
}

type EvalRow = Record<string, string | number | boolean | null>;

function MetricsView({ metrics }: { metrics: Record<string, unknown> }) {
  const results = metrics.results;
  if (Array.isArray(results)) {
    const rows = results as EvalRow[];
    const cols = ["difficulty", "ocr", "top1_accuracy", "top5_accuracy", "confident_coverage", "confident_precision", "open_set_false_confident_rate", "latency_ms_median"].filter((c) => c in rows[0]);
    return (
      <div className="overflow-x-auto">
        <table className="mt-2 w-full min-w-[640px] text-xs">
          <thead className="text-left text-charcoal-400">
            <tr>{cols.map((c) => <th key={c} className="py-1 pr-3 font-normal">{c.replace(/_/g, " ")}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-t border-paper-200">
                {cols.map((c) => <td key={c} className="py-1 pr-3 tabular-nums">{String(r[c])}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  if (results && typeof results === "object") {
    return (
      <table className="mt-2 text-xs">
        <tbody>
          {Object.entries(results as Record<string, Record<string, number>>).map(([algo, m]) => (
            <tr key={algo} className="border-t border-paper-200">
              <td className="py-1 pr-4 font-medium">{algo}</td>
              {Object.entries(m).map(([k, v]) => <td key={k} className="py-1 pr-4 tabular-nums">{k} {v}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    );
  }
  return <pre className="mt-2 overflow-auto text-xs">{JSON.stringify(metrics, null, 2)}</pre>;
}

export default function AdminModels() {
  const { data, error, loading, reload } = useApi<Models>("/admin/models");
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading || !data) return <Skeleton className="h-64 w-full" />;
  return (
    <div className="space-y-12">
      <PageHeader title="AI models" description="What's running now, whether it's healthy, and the evaluation results recorded for each model." />
      <section>
        <h2 className="mb-3 text-lg">Health check</h2>
        <div className="flex flex-wrap gap-3">
          {Object.entries(data.health).map(([k, v]) => (
            <div key={k} className="rounded-xl border border-paper-200 bg-white px-4 py-3 text-sm">
              <p className="font-medium text-ink">{k.replace("_", " ")}</p>
              <p className="mt-1 flex items-center gap-2">
                <Badge tone={v.ok ? "good" : "bad"}>{v.ok ? "Healthy" : "Unavailable"}</Badge>
                <span className="text-xs text-charcoal-400">{v.ms != null ? `${v.ms} ms` : v.engine ?? v.error ?? ""}</span>
              </p>
            </div>
          ))}
        </div>
      </section>
      <section>
        <h2 className="mb-3 text-lg">Active configuration</h2>
        <table className="w-full max-w-2xl text-sm">
          <tbody>
            {data.active.map((m) => (
              <tr key={m.kind} className="border-b border-paper-200">
                <td className="py-2 text-charcoal-400">{m.kind.replace(/_/g, " ")}</td>
                <td className="py-2 font-medium text-ink">{m.name}</td>
                <td className="py-2 text-charcoal-400">{m.version}</td>
                <td className="py-2 text-right text-charcoal-400">{m.dim ? `${m.dim}-d` : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section>
        <h2 className="mb-3 text-lg">Model registry and evaluations</h2>
        <ul className="space-y-4">
          {data.registered.map((m) => (
            <li key={m.id} className="rounded-xl border border-paper-200 bg-white p-4">
              <p className="flex flex-wrap items-center gap-2 font-medium text-ink">
                {m.name} <span className="font-normal text-charcoal-400">{m.version}</span> <Badge>{m.kind.replace(/_/g, " ")}</Badge>
              </p>
              {m.notes && <p className="mt-1 text-xs text-charcoal-400">{m.notes}</p>}
              {m.metrics ? <MetricsView metrics={m.metrics} /> : <p className="mt-1 text-xs text-charcoal-400">No evaluation recorded. Run the evaluation scripts and re-seed to attach results.</p>}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
