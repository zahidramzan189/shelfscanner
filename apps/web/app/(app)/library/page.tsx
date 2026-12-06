"use client";

import { useState } from "react";
import clsx from "clsx";
import { BookMarked, LibraryBig, List } from "lucide-react";
import { Shelf3D } from "@/components/fx/Shelf3D";
import { useApi, useDebounced } from "@/hooks/useApi";
import { BookRow } from "@/components/books/BookCover";
import { ButtonLink } from "@/components/ui/Button";
import { Select } from "@/components/ui/Field";
import { Badge, EmptyState, ErrorState, PageHeader, Pagination, SkeletonList } from "@/components/ui/States";
import { StarRating } from "@/features/books/LibraryControls";
import { STATUS_LABEL } from "@/lib/format";
import type { LibraryEntry, Paged, ReadingStatus } from "@/types";

const TABS: (ReadingStatus | "")[] = ["", "reading", "want_to_read", "completed", "abandoned"];

export default function LibraryPage() {
  const [status, setStatus] = useState<ReadingStatus | "">("");
  const [sort, setSort] = useState("recent");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [view, setView] = useState<"list" | "shelf">("shelf");
  const dq = useDebounced(q);
  const { data, error, loading, reload } = useApi<Paged<LibraryEntry> & { counts: Record<string, number> }>("/library", { status, sort, q: dq, page, size: 20 });
  const counts = data?.counts ?? {};
  const all = Object.values(counts).reduce((a, b) => a + b, 0);

  return (
    <>
      <PageHeader title="Library" description="Everything you've saved, scanned or read." actions={<ButtonLink href="/discover" variant="secondary">Add books</ButtonLink>} />
      <div className="-mx-1 mb-5 flex gap-1 overflow-x-auto pb-1" role="tablist" aria-label="Reading status">
        {TABS.map((t) => (
          <button
            key={t || "all"}
            role="tab"
            aria-selected={status === t}
            onClick={() => { setStatus(t); setPage(1); }}
            className={clsx("whitespace-nowrap rounded-full px-4 py-1.5 text-sm", status === t ? "bg-ink text-white" : "text-charcoal hover:bg-paper-200")}
          >
            {t ? STATUS_LABEL[t] : "All"} <span className="ml-1 tabular-nums opacity-70">{t ? counts[t] ?? 0 : all}</span>
          </button>
        ))}
      </div>
      <div className="mb-2 flex flex-col gap-3 sm:flex-row">
        <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Filter by title" className="field-input sm:max-w-xs" aria-label="Filter library by title" />
        <div className="inline-flex rounded-lg border border-paper-300 bg-white p-0.5 sm:ml-auto" role="radiogroup" aria-label="Library view">
          {(["shelf", "list"] as const).map((v) => (
            <button key={v} role="radio" aria-checked={view === v} onClick={() => setView(v)} className={clsx("flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm", view === v ? "bg-ink text-white" : "text-charcoal")}>
              {v === "shelf" ? <LibraryBig className="h-4 w-4" aria-hidden /> : <List className="h-4 w-4" aria-hidden />}
              {v === "shelf" ? "Shelf" : "List"}
            </button>
          ))}
        </div>
        <Select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort" className="sm:w-48">
          <option value="recent">Recently updated</option>
          <option value="title">Title</option>
          <option value="progress">Progress</option>
        </Select>
      </div>
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading && !data ? (
        <SkeletonList rows={6} />
      ) : !data?.items.length ? (
        <div className="mt-6">
          <EmptyState icon={<BookMarked className="h-6 w-6" />} title={all ? "Nothing here" : "Your library is empty"} body={all ? "No books match this view." : "Scan a book or browse the catalog to add your first one."} action={!all ? <ButtonLink href="/scan">Scan a book</ButtonLink> : undefined} />
        </div>
      ) : (
        <>
          {view === "shelf" ? (
            <div className="mt-6 space-y-10">
              {Array.from({ length: Math.ceil(data.items.length / 8) }, (_, r) => data.items.slice(r * 8, r * 8 + 8)).map((row, r) => (
                <Shelf3D
                  key={r}
                  width={104}
                  books={row.map((e) => ({ ...e.book, entry: e }))}
                  caption={(b) => {
                    const e = (b as unknown as { entry: LibraryEntry }).entry;
                    return e.status === "reading" ? (
                      <span className="flex items-center gap-1.5 text-xs text-charcoal-400">
                        <span className="h-1 w-12 rounded-full bg-paper-200"><span className="block h-1 rounded-full bg-cloth" style={{ width: `${e.progress_percent ?? 0}%` }} /></span>
                        {Math.round(e.progress_percent ?? 0)}%
                      </span>
                    ) : (
                      <span className="text-xs text-charcoal-400">{STATUS_LABEL[e.status]}</span>
                    );
                  }}
                />
              ))}
            </div>
          ) : (
          <div className="divide-y divide-paper-200">
            {data.items.map((e) => (
              <BookRow key={e.id} book={e.book} right={<Badge tone={e.status === "completed" ? "good" : e.status === "reading" ? "warn" : "neutral"}>{STATUS_LABEL[e.status]}</Badge>}>
                <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-charcoal-400">
                  {e.status === "reading" && (
                    <span className="flex items-center gap-2">
                      <span className="h-1.5 w-24 rounded-full bg-paper-200">
                        <span className="block h-1.5 rounded-full bg-cloth" style={{ width: `${e.progress_percent ?? 0}%` }} />
                      </span>
                      {Math.round(e.progress_percent ?? 0)}%
                    </span>
                  )}
                  {e.rating && <StarRating value={e.rating} size="sm" />}
                  {e.finished_at && <span>Finished {new Date(e.finished_at).toLocaleDateString()}</span>}
                  {e.source === "scan" && <span>Added from a scan</span>}
                </div>
                {e.notes && <p className="mt-1.5 line-clamp-2 text-sm text-charcoal">{e.notes}</p>}
              </BookRow>
            ))}
          </div>
          )}
          <Pagination page={page} size={20} total={data.total} onPage={setPage} />
        </>
      )}
    </>
  );
}
