"use client";

import Link from "next/link";
import { useState } from "react";
import clsx from "clsx";
import { api, errorMessage } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, PageHeader, SkeletonList } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { relativeTime } from "@/lib/format";

interface Report { id: string; target_type: string; target_id: string; reason: string; status: string; created_at: string; note: string | null; content: { body: string; hidden: boolean; book_id: string } | null }

export default function AdminReports() {
  const toast = useToast();
  const [status, setStatus] = useState<"open" | "resolved" | "dismissed">("open");
  const { data, error, loading, reload } = useApi<Report[]>("/admin/reports", { status });

  async function resolve(r: Report, s: "resolved" | "dismissed", hide: boolean) {
    try {
      await api(`/admin/reports/${r.id}/resolve`, { method: "POST", body: { status: s, hide_content: hide } });
      toast(hide ? "Review hidden" : s === "dismissed" ? "Report dismissed" : "Report resolved");
      void reload();
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  }

  return (
    <>
      <PageHeader title="Moderation" description="Reports from readers about public reviews." />
      <div className="mb-5 flex gap-1" role="tablist">
        {(["open", "resolved", "dismissed"] as const).map((s) => (
          <button key={s} role="tab" aria-selected={status === s} onClick={() => setStatus(s)} className={clsx("rounded-full px-4 py-1.5 text-sm capitalize", status === s ? "bg-ink text-white" : "hover:bg-paper-200")}>
            {s}
          </button>
        ))}
      </div>
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading ? (
        <SkeletonList />
      ) : !data?.length ? (
        <EmptyState title={status === "open" ? "Nothing to review" : `No ${status} reports`} />
      ) : (
        <ul className="space-y-4">
          {data.map((r) => (
            <li key={r.id} className="rounded-xl border border-paper-200 bg-white p-4">
              <p className="text-sm text-charcoal-400">
                Reported {relativeTime(r.created_at)}: <span className="text-ink">{r.reason}</span>
              </p>
              {r.content ? (
                <blockquote className="mt-3 border-l-2 border-paper-300 pl-3 text-[15px] text-charcoal">
                  {r.content.body}
                  <Link href={`/books/${r.content.book_id}`} className="link ml-2 text-xs">
                    View book
                  </Link>
                </blockquote>
              ) : (
                <p className="mt-2 text-sm text-charcoal-400">The reported content no longer exists.</p>
              )}
              {r.note && <p className="mt-2 text-xs text-charcoal-400">Note: {r.note}</p>}
              {status === "open" && (
                <div className="mt-4 flex gap-2">
                  <Button size="sm" variant="danger" onClick={() => resolve(r, "resolved", true)}>
                    Hide review
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => resolve(r, "dismissed", false)}>
                    Dismiss report
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
