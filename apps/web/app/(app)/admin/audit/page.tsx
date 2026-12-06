"use client";

import { useState } from "react";
import { useApi, useDebounced } from "@/hooks/useApi";
import { ErrorState, PageHeader, Pagination, SkeletonList } from "@/components/ui/States";

interface Entry { id: string; action: string; actor: string | null; target_type: string | null; target_id: string | null; ip_address: string | null; details: Record<string, unknown> | null; created_at: string }

export default function AdminAudit() {
  const [action, setAction] = useState("");
  const [page, setPage] = useState(1);
  const da = useDebounced(action);
  const { data, error, loading, reload } = useApi<{ items: Entry[]; total: number }>("/admin/audit-logs", { action: da, page, size: 50 });
  return (
    <>
      <PageHeader title="Audit log" description="Sign-ins, password events, catalog edits and administrative changes." />
      <input value={action} onChange={(e) => { setAction(e.target.value); setPage(1); }} placeholder="Filter by action prefix, e.g. auth. or admin." className="field-input mb-4 max-w-sm" aria-label="Filter by action" />
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading && !data ? (
        <SkeletonList />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-paper-200 bg-white">
          <table className="w-full min-w-[760px] text-sm">
            <thead className="border-b border-paper-200 text-left text-xs text-charcoal-400">
              <tr>
                <th className="p-3 font-normal">When</th>
                <th className="p-3 font-normal">Action</th>
                <th className="p-3 font-normal">Actor</th>
                <th className="p-3 font-normal">Target</th>
                <th className="p-3 font-normal">IP</th>
                <th className="p-3 font-normal">Details</th>
              </tr>
            </thead>
            <tbody>
              {data?.items.map((e) => (
                <tr key={e.id} className="border-b border-paper-200 align-top last:border-0">
                  <td className="whitespace-nowrap p-3 text-charcoal-400">{new Date(e.created_at).toLocaleString()}</td>
                  <td className="p-3 font-mono text-xs">{e.action}</td>
                  <td className="p-3">{e.actor ?? "—"}</td>
                  <td className="p-3 text-xs">{e.target_type ? `${e.target_type} ${e.target_id?.slice(0, 8)}` : "—"}</td>
                  <td className="p-3 text-xs">{e.ip_address ?? "—"}</td>
                  <td className="max-w-[240px] truncate p-3 font-mono text-xs text-charcoal-400">{e.details ? JSON.stringify(e.details) : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} size={50} total={data.total} onPage={setPage} />}
    </>
  );
}
