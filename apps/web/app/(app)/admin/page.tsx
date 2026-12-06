"use client";

import { useApi } from "@/hooks/useApi";
import { CountUp } from "@/components/fx/Effects";
import { DailyBars, SERIES } from "@/components/charts/Charts";
import { ErrorState, PageHeader, Skeleton } from "@/components/ui/States";
import { percent } from "@/lib/format";

interface Overview {
  generated_at: string;
  users: { total: number; active_7d: number; verified: number; signups_per_day: { date: string; value: number }[] };
  catalog: { books: number };
  scans: { last_30d: number; per_day: { date: string; value: number }[]; by_status: Record<string, number>; user_reviewed: number; user_confirmed_accuracy: number | null; latency_ms_p50: number | null; latency_ms_p95: number | null };
  inference: { kind: string; avg_latency_ms: number; count: number; failures: number }[];
  api_24h: { requests: number; errors_5xx: number; errors_4xx: number; avg_latency_ms: number | null };
}

export default function AdminOverview() {
  const { data, error, loading, reload } = useApi<Overview>("/admin/overview");
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading || !data) return <Skeleton className="h-96 w-full" />;
  const figures: [string, string | number, string?][] = [
    ["Registered users", data.users.total, `${data.users.verified} verified`],
    ["Active in last 7 days", data.users.active_7d],
    ["Books in catalog", data.catalog.books],
    ["Scans, last 30 days", data.scans.last_30d],
    ["Top guess confirmed by users", percent(data.scans.user_confirmed_accuracy, 1), data.scans.user_reviewed ? `${data.scans.user_reviewed} reviewed scans` : "No reviewed scans yet"],
    ["Scan latency p50", data.scans.latency_ms_p50 != null ? `${Math.round(data.scans.latency_ms_p50)} ms` : "—", data.scans.latency_ms_p95 != null ? `p95 ${Math.round(data.scans.latency_ms_p95)} ms` : undefined],
    ["API requests, 24 h", data.api_24h.requests, `${data.api_24h.errors_5xx} server errors, ${data.api_24h.errors_4xx} client errors`],
  ];
  return (
    <div className="space-y-12">
      <PageHeader title="Platform overview" description={`Live figures from this deployment's database, generated ${new Date(data.generated_at).toLocaleString()}. Demo accounts created by the seed script are named demo_reader_*.`} />
      <dl className="grid grid-cols-2 gap-x-8 gap-y-6 md:grid-cols-4">
        {figures.map(([label, value, sub]) => (
          <div key={label} className="panel-lux p-4">
            <dt className="text-xs text-charcoal-400">{label}</dt>
            <dd className="font-serif text-3xl tabular-nums text-ink">{typeof value === "number" ? <CountUp value={value} /> : value}</dd>
            {sub && <dd className="text-xs text-charcoal-400">{sub}</dd>}
          </div>
        ))}
      </dl>
      <div className="grid gap-10 lg:grid-cols-2">
        <section>
          <h2 className="text-lg">New users per day</h2>
          <p className="mb-3 text-sm text-charcoal-400">Last 30 days</p>
          <DailyBars data={data.users.signups_per_day} name="Sign-ups" color={SERIES[2]} />
        </section>
        <section>
          <h2 className="text-lg">Scans per day</h2>
          <p className="mb-3 text-sm text-charcoal-400">Last 30 days</p>
          <DailyBars data={data.scans.per_day} name="Scans" />
        </section>
      </div>
      <div className="grid gap-10 lg:grid-cols-2">
        <section>
          <h2 className="mb-3 text-lg">Recognition outcomes, last 30 days</h2>
          <table className="w-full text-sm">
            <tbody>
              {Object.entries(data.scans.by_status).map(([k, v]) => (
                <tr key={k} className="border-b border-paper-200">
                  <td className="py-2 capitalize">{k}</td>
                  <td className="py-2 text-right tabular-nums">{v}</td>
                  <td className="py-2 pl-4 text-right tabular-nums text-charcoal-400">{percent(v / Math.max(1, data.scans.last_30d))}</td>
                </tr>
              ))}
              {!Object.keys(data.scans.by_status).length && (
                <tr>
                  <td className="py-2 text-charcoal-400">No scans in this period.</td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
        <section>
          <h2 className="mb-3 text-lg">Model inference, last 30 days</h2>
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-charcoal-400">
              <tr>
                <th className="pb-2 font-normal">Kind</th>
                <th className="pb-2 text-right font-normal">Calls</th>
                <th className="pb-2 text-right font-normal">Avg latency</th>
                <th className="pb-2 text-right font-normal">Failures</th>
              </tr>
            </thead>
            <tbody>
              {data.inference.map((r) => (
                <tr key={r.kind} className="border-t border-paper-200">
                  <td className="py-2">{r.kind.replace("_", " ")}</td>
                  <td className="py-2 text-right tabular-nums">{r.count}</td>
                  <td className="py-2 text-right tabular-nums">{Math.round(r.avg_latency_ms)} ms</td>
                  <td className="py-2 text-right tabular-nums">{r.failures}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  );
}
