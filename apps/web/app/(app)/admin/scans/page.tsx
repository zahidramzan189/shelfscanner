"use client";

import { useState } from "react";
import { useApi } from "@/hooks/useApi";
import { Select } from "@/components/ui/Field";
import { Badge, ErrorState, PageHeader, Skeleton } from "@/components/ui/States";
import { relativeTime } from "@/lib/format";

interface ScanStats {
  days: number;
  breakdown: { recognition_status: string | null; confirmation_status: string; processing_status: string; count: number; avg_ms: number | null; avg_confidence: number | null }[];
  recent: { id: string; created_at: string; recognition_status: string | null; confirmation_status: string; confidence: number | null; processing_ms: number | null; error: string | null; best_book: string | null }[];
}

export default function AdminScans() {
  const [days, setDays] = useState(30);
  const { data, error, loading, reload } = useApi<ScanStats>("/admin/scans", { days });
  if (error) return <ErrorState error={error} onRetry={reload} />;
  const total = data?.breakdown.reduce((a, b) => a + b.count, 0) ?? 0;
  const reviewed = data?.breakdown.filter((b) => b.confirmation_status === "confirmed" || b.confirmation_status === "corrected") ?? [];
  const confirmed = reviewed.filter((b) => b.confirmation_status === "confirmed").reduce((a, b) => a + b.count, 0);
  const reviewedN = reviewed.reduce((a, b) => a + b.count, 0);
  return (
    <>
      <PageHeader
        title="Scan analytics"
        description="Recognition outcomes, user confirmations and processing time. Users' confirmations are the only real-world accuracy signal."
        actions={
          <Select value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Time range">
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </Select>
        }
      />
      {loading || !data ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <div className="space-y-10">
          <p className="text-sm text-charcoal">
            {total} scans. Of {reviewedN} that users reviewed, {confirmed} confirmed the top guess
            {reviewedN ? ` (${Math.round((100 * confirmed) / reviewedN)}%)` : ""}.
          </p>
          <div className="overflow-x-auto rounded-xl border border-paper-200 bg-white">
            <table className="w-full min-w-[600px] text-sm">
              <thead className="border-b border-paper-200 text-left text-xs text-charcoal-400">
                <tr>
                  <th className="p-3 font-normal">Recognition</th>
                  <th className="p-3 font-normal">User review</th>
                  <th className="p-3 text-right font-normal">Scans</th>
                  <th className="p-3 text-right font-normal">Avg confidence</th>
                  <th className="p-3 text-right font-normal">Avg time</th>
                </tr>
              </thead>
              <tbody>
                {data.breakdown.map((b, i) => (
                  <tr key={i} className="border-b border-paper-200 last:border-0">
                    <td className="p-3">{b.recognition_status ?? b.processing_status}</td>
                    <td className="p-3">{b.confirmation_status}</td>
                    <td className="p-3 text-right tabular-nums">{b.count}</td>
                    <td className="p-3 text-right tabular-nums">{b.avg_confidence != null ? `${Math.round(b.avg_confidence * 100)}%` : "—"}</td>
                    <td className="p-3 text-right tabular-nums">{b.avg_ms != null ? `${Math.round(b.avg_ms)} ms` : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <section>
            <h2 className="mb-3 text-lg">Most recent scans</h2>
            <ul className="divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white text-sm">
              {data.recent.map((s) => (
                <li key={s.id} className="flex flex-wrap items-center gap-3 p-3">
                  <span className="min-w-0 flex-1 truncate">{s.best_book ?? (s.error ? `Failed: ${s.error}` : "Not identified")}</span>
                  <Badge tone={s.recognition_status === "confident" ? "good" : s.recognition_status === "possible" ? "warn" : "neutral"}>{s.recognition_status ?? "n/a"}</Badge>
                  <Badge>{s.confirmation_status}</Badge>
                  <span className="w-16 text-right tabular-nums text-charcoal-400">{s.processing_ms ? `${Math.round(s.processing_ms)} ms` : ""}</span>
                  <span className="w-24 text-right text-xs text-charcoal-400">{relativeTime(s.created_at)}</span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </>
  );
}
