"use client";

import Link from "next/link";
import { useState } from "react";
import { Camera, Trash2 } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { useApi, useDebounced } from "@/hooks/useApi";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Badge, EmptyState, ErrorState, PageHeader, Pagination, SkeletonList } from "@/components/ui/States";
import { Select } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { relativeTime } from "@/lib/format";
import type { Paged, Scan } from "@/types";

const CONFIRM_LABEL = { pending: "Not reviewed", confirmed: "Confirmed", corrected: "Corrected", rejected: "Rejected" };

export default function HistoryPage() {
  const toast = useToast();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [clearOpen, setClearOpen] = useState(false);
  const dq = useDebounced(q);
  const { data, error, loading, reload } = useApi<Paged<Scan>>("/scanner/history", { q: dq, status, page, size: 15 });

  async function remove(id: string) {
    try {
      await api(`/scanner/history/${id}`, { method: "DELETE" });
      toast("Scan deleted");
      void reload();
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  }

  return (
    <>
      <PageHeader
        title="Scan history"
        description="Every photo you've scanned and what it was matched to. Photos are removed automatically after the retention period."
        actions={
          <>
            <ButtonLink href="/scan">
              <Camera className="h-4 w-4" aria-hidden /> New scan
            </ButtonLink>
            {!!data?.total && (
              <Button variant="ghost" onClick={() => setClearOpen(true)}>
                Delete all
              </Button>
            )}
          </>
        }
      />
      <div className="mb-6 flex flex-col gap-3 sm:flex-row">
        <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Search by title or cover text" className="field-input sm:max-w-xs" aria-label="Search scans" />
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Filter by result" className="sm:w-48">
          <option value="">All results</option>
          <option value="confident">Confident</option>
          <option value="possible">Possible</option>
          <option value="uncertain">Not identified</option>
          <option value="failed">Failed</option>
        </Select>
      </div>
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading && !data ? (
        <SkeletonList rows={5} />
      ) : !data?.items.length ? (
        <EmptyState icon={<Camera className="h-6 w-6" />} title={q || status ? "No scans match these filters" : "No scans yet"} body={q || status ? "Clear the filters to see everything." : "Your scans will appear here."} action={!q && !status ? <ButtonLink href="/scan">Scan a book</ButtonLink> : undefined} />
      ) : (
        <>
          <ul className="divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white">
            {data.items.map((s) => {
              const book = s.confirmed_book ?? s.best_book;
              return (
                <li key={s.id} className="flex items-center gap-4 p-3 sm:p-4">
                  <Link href={`/scan/${s.id}`} className="flex min-w-0 flex-1 items-center gap-4">
                    {s.thumbnail_url ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={s.thumbnail_url} alt="" className="h-16 w-12 shrink-0 rounded object-cover" />
                    ) : (
                      <span className="flex h-16 w-12 shrink-0 items-center justify-center rounded bg-paper-200 text-[10px] text-charcoal-400">No photo</span>
                    )}
                    <div className="min-w-0">
                      <p className="truncate font-serif text-ink">{book?.title ?? "Not identified"}</p>
                      <p className="text-xs text-charcoal-400">
                        {relativeTime(s.created_at)}
                        {s.confidence != null && s.processing_status === "completed" ? `, ${Math.round(s.confidence * 100)}% confidence` : ""}
                      </p>
                    </div>
                  </Link>
                  <div className="hidden gap-2 sm:flex">
                    {s.processing_status === "failed" ? <Badge tone="bad">Failed</Badge> : <Badge tone={s.recognition_status === "confident" ? "good" : s.recognition_status === "possible" ? "warn" : "neutral"}>{s.recognition_status ?? "Pending"}</Badge>}
                    <Badge>{CONFIRM_LABEL[s.confirmation_status]}</Badge>
                  </div>
                  <Button size="sm" variant="ghost" aria-label={`Delete scan of ${book?.title ?? "unidentified book"}`} onClick={() => remove(s.id)}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </li>
              );
            })}
          </ul>
          <Pagination page={page} size={15} total={data.total} onPage={setPage} />
        </>
      )}
      <Modal
        open={clearOpen}
        onClose={() => setClearOpen(false)}
        title="Delete all scans?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setClearOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={async () => {
                await api("/scanner/history", { method: "DELETE" }).catch((e) => toast(errorMessage(e), "error"));
                setClearOpen(false);
                toast("Scan history deleted");
                void reload();
              }}
            >
              Delete all scans
            </Button>
          </>
        }
      >
        <p className="text-charcoal">This removes every scan and its photo. Books you added to your library stay there.</p>
      </Modal>
    </>
  );
}
