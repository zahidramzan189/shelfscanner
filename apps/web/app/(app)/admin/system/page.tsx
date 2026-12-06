"use client";

import { useApi } from "@/hooks/useApi";
import { Badge, ErrorState, PageHeader, Skeleton } from "@/components/ui/States";
import { relativeTime } from "@/lib/format";

interface System {
  database: { ok: boolean; size_bytes: number | null; tables: Record<string, number>; pgvector: boolean };
  redis: { configured: boolean; ok?: boolean; error?: string };
  storage: { backend: string; ok: boolean };
  environment: string;
  jobs: { id: string; name: string; status: string; started_at: string; finished_at: string | null; details: Record<string, unknown> | null; error: string | null }[];
}
interface Usage { routes: { route: string; method: string; count: number; avg_ms: number; errors_5xx: number }[] }
interface Errors { api_errors: { route: string; method: string; status_code: number; created_at: string }[]; failed_jobs: { name: string; error: string; started_at: string }[] }

export default function AdminSystem() {
  const sys = useApi<System>("/admin/system");
  const usage = useApi<Usage>("/admin/api-usage", { hours: 24 });
  const errors = useApi<Errors>("/admin/errors");
  if (sys.error) return <ErrorState error={sys.error} onRetry={sys.reload} />;
  if (!sys.data) return <Skeleton className="h-64 w-full" />;
  const d = sys.data;
  return (
    <div className="space-y-12">
      <PageHeader title="System health" description={`Environment: ${d.environment}`} />
      <div className="flex flex-wrap gap-3">
        {[
          ["PostgreSQL", d.database.ok, d.database.size_bytes ? `${(d.database.size_bytes / 1024 / 1024).toFixed(1)} MB, pgvector ${d.database.pgvector ? "on" : "off"}` : ""],
          ["Redis", d.redis.configured ? !!d.redis.ok : null, d.redis.configured ? d.redis.error ?? "" : "Not configured: in-memory rate limiting"],
          [`Storage (${d.storage.backend})`, d.storage.ok, ""],
        ].map(([name, ok, sub]) => (
          <div key={name as string} className="rounded-xl border border-paper-200 bg-white px-4 py-3 text-sm">
            <p className="font-medium text-ink">{name}</p>
            <p className="mt-1 flex items-center gap-2">
              <Badge tone={ok === null ? "neutral" : ok ? "good" : "bad"}>{ok === null ? "Off" : ok ? "Healthy" : "Down"}</Badge>
              <span className="text-xs text-charcoal-400">{sub as string}</span>
            </p>
          </div>
        ))}
      </div>
      <div className="grid gap-10 lg:grid-cols-2">
        <section>
          <h2 className="mb-3 text-lg">Background jobs</h2>
          {!d.jobs.length ? (
            <p className="text-sm text-charcoal-400">No job runs yet. Start the worker service to run scheduled jobs.</p>
          ) : (
            <ul className="divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white text-sm">
              {d.jobs.map((j) => (
                <li key={j.id} className="p-3">
                  <p className="flex items-center gap-2">
                    <span className="font-medium text-ink">{j.name.replace(/_/g, " ")}</span>
                    <Badge tone={j.status === "succeeded" ? "good" : j.status === "failed" ? "bad" : "warn"}>{j.status}</Badge>
                    <span className="ml-auto text-xs text-charcoal-400">{relativeTime(j.started_at)}</span>
                  </p>
                  {(j.error || j.details) && <p className="mt-1 truncate text-xs text-charcoal-400">{j.error ?? JSON.stringify(j.details)}</p>}
                </li>
              ))}
            </ul>
          )}
        </section>
        <section>
          <h2 className="mb-3 text-lg">Rows per table</h2>
          <div className="max-h-80 overflow-y-auto rounded-xl border border-paper-200 bg-white">
            <table className="w-full text-sm">
              <tbody>
                {Object.entries(d.database.tables).map(([t, n]) => (
                  <tr key={t} className="border-b border-paper-200 last:border-0">
                    <td className="px-3 py-1.5">{t}</td>
                    <td className="px-3 py-1.5 text-right tabular-nums">{n}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
      <section>
        <h2 className="mb-3 text-lg">API usage, last 24 hours</h2>
        <div className="overflow-x-auto rounded-xl border border-paper-200 bg-white">
          <table className="w-full min-w-[600px] text-sm">
            <thead className="border-b border-paper-200 text-left text-xs text-charcoal-400">
              <tr>
                <th className="p-3 font-normal">Route</th>
                <th className="p-3 text-right font-normal">Requests</th>
                <th className="p-3 text-right font-normal">Avg latency</th>
                <th className="p-3 text-right font-normal">5xx</th>
              </tr>
            </thead>
            <tbody>
              {usage.data?.routes.map((r) => (
                <tr key={r.method + r.route} className="border-b border-paper-200 last:border-0">
                  <td className="p-3 font-mono text-xs">{r.method} {r.route}</td>
                  <td className="p-3 text-right tabular-nums">{r.count}</td>
                  <td className="p-3 text-right tabular-nums">{r.avg_ms} ms</td>
                  <td className="p-3 text-right tabular-nums">{r.errors_5xx}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section>
        <h2 className="mb-3 text-lg">Recent server errors</h2>
        {!errors.data?.api_errors.length && !errors.data?.failed_jobs.length ? (
          <p className="text-sm text-charcoal-400">No server errors recorded.</p>
        ) : (
          <ul className="divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white text-sm">
            {errors.data?.api_errors.map((e, i) => (
              <li key={i} className="flex gap-3 p-3">
                <Badge tone="bad">{e.status_code}</Badge>
                <span className="font-mono text-xs">{e.method} {e.route}</span>
                <span className="ml-auto text-xs text-charcoal-400">{relativeTime(e.created_at)}</span>
              </li>
            ))}
            {errors.data?.failed_jobs.map((j, i) => (
              <li key={`j${i}`} className="flex gap-3 p-3">
                <Badge tone="bad">job</Badge>
                <span className="truncate text-xs">{j.name}: {j.error}</span>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-2 text-xs text-charcoal-400">Stack traces are written to the API logs (with the request ID), never returned to clients.</p>
      </section>
    </div>
  );
}
