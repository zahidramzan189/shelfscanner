"use client";

import Link from "next/link";
import { use, useState } from "react";
import { motion } from "framer-motion";
import { CheckCircle2, HelpCircle, RotateCcw, ScanLine, XCircle } from "lucide-react";
import clsx from "clsx";
import { api, errorMessage } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Badge, ErrorState, Skeleton } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { BookCover } from "@/components/books/BookCover";
import { Book3D } from "@/components/fx/Book3D";
import { CountUp } from "@/components/fx/Effects";
import { BookPicker } from "@/features/books/BookPicker";
import { STAGE_LABELS } from "@/features/scanner/StageReadout";
import { authorsOf, relativeTime } from "@/lib/format";
import type { BookCard, Scan } from "@/types";

const VERDICT = {
  confident: { icon: CheckCircle2, title: "We're confident this is the book", tone: "text-cloth" },
  possible: { icon: HelpCircle, title: "This might be the book", tone: "text-brass-600" },
  uncertain: { icon: XCircle, title: "We couldn't identify this book with confidence", tone: "text-charcoal" },
};

function ConfidenceRing({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const r = 34;
  const c = 2 * Math.PI * r;
  const color = value >= 0.75 ? "#1E9277" : value >= 0.45 ? "#C08A17" : "#6B707C";
  return (
    <div className="relative h-24 w-24 shrink-0" role="img" aria-label={`Confidence ${pct} percent`}>
      <svg viewBox="0 0 80 80" className="h-full w-full -rotate-90">
        <circle cx="40" cy="40" r={r} fill="none" stroke="#E7E9E3" strokeWidth="7" />
        <motion.circle cx="40" cy="40" r={r} fill="none" stroke={color} strokeWidth="7" strokeLinecap="round" strokeDasharray={c}
          initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c * (1 - value) }} transition={{ duration: 1.2, ease: [0.22, 1, 0.36, 1], delay: 0.3 }} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-serif text-2xl text-ink tabular-nums"><CountUp value={pct} /></span>
        <span className="-mt-1 text-[10px] text-charcoal-400">% sure</span>
      </div>
    </div>
  );
}

function Confidence({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  return (
    <div className="flex items-center gap-2" aria-label={`Confidence ${pct} percent`}>
      <div className="h-1.5 w-24 rounded-full bg-paper-200">
        <motion.div initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 0.6, ease: "easeOut" }} className={clsx("h-1.5 rounded-full", value >= 0.75 ? "bg-cloth" : value >= 0.45 ? "bg-brass" : "bg-charcoal-400")} />
      </div>
      <span className="text-xs tabular-nums text-charcoal-400">{pct}%</span>
    </div>
  );
}

export default function ScanResult({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const toast = useToast();
  const { data: scan, error, loading, reload, setData } = useApi<Scan>(`/scanner/history/${id}`);
  const [busy, setBusy] = useState<string | null>(null);
  const [picker, setPicker] = useState(false);

  async function act(label: string, fn: () => Promise<Scan>, done: string) {
    setBusy(label);
    try {
      setData(await fn());
      toast(done);
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setBusy(null);
    }
  }
  const confirm = (book: BookCard) =>
    act("confirm-" + book.id, () => api<Scan>(`/scanner/history/${id}/confirm`, { method: "POST", body: { book_id: book.id, add_to_library: true } }), `Added “${book.title}” to your library`);

  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading || !scan)
    return (
      <div className="grid gap-8 md:grid-cols-[280px_1fr]">
        <Skeleton className="aspect-[3/4] w-full" />
        <div className="space-y-4">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-32 w-full" />
        </div>
      </div>
    );

  const verdict = scan.recognition_status ? VERDICT[scan.recognition_status] : null;
  const settled = scan.confirmation_status === "confirmed" || scan.confirmation_status === "corrected";
  const [best, ...alts] = scan.candidates;

  return (
    <div className="grid gap-10 md:grid-cols-[280px_1fr]">
      <aside className="space-y-4">
        {scan.image_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={scan.image_url} alt="Your scanned photo" className="w-full rounded-xl object-cover shadow-panel" />
        ) : (
          <div className="flex aspect-[3/4] items-center justify-center rounded-xl bg-paper-200 p-6 text-center text-sm text-charcoal-400">The photo was deleted under the retention policy. The result is kept.</div>
        )}
        <p className="text-xs text-charcoal-400">
          Scanned {relativeTime(scan.created_at)}
          {scan.processing_ms ? `, processed in ${(scan.processing_ms / 1000).toFixed(1)} s` : ""}
        </p>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" loading={busy === "rescan"} disabled={!scan.image_available} onClick={() => act("rescan", () => api<Scan>(`/scanner/history/${id}/rescan`, { method: "POST" }), "Scan re-run")}>
            <RotateCcw className="h-3.5 w-3.5" aria-hidden /> Run again
          </Button>
          <ButtonLink href="/scan" variant="ghost" size="sm">
            <ScanLine className="h-3.5 w-3.5" aria-hidden /> New scan
          </ButtonLink>
        </div>
      </aside>

      <section className="min-w-0">
        {scan.processing_status === "failed" ? (
          <div>
            <h1 className="text-2xl">This scan couldn&apos;t be processed</h1>
            <p className="mt-2 text-charcoal-400">{scan.error ?? "Try another photo with the whole cover visible."}</p>
          </div>
        ) : scan.processing_status !== "completed" ? (
          <div>
            <h1 className="text-2xl">Recognition hasn&apos;t run yet</h1>
            <Button className="mt-4" loading={busy === "rescan"} onClick={() => act("rescan", () => api<Scan>(`/scanner/recognize`, { method: "POST", body: { scan_id: id } }), "Recognition complete")}>
              Recognise now
            </Button>
          </div>
        ) : (
          <>
            {settled && scan.confirmed_book ? (
              <div className="mb-8 flex items-center gap-3 rounded-xl bg-cloth-100 px-4 py-3 text-cloth-600">
                <CheckCircle2 className="h-5 w-5" aria-hidden />
                <span>
                  You confirmed this is{" "}
                  <Link href={`/books/${scan.confirmed_book.id}`} className="font-medium underline">
                    {scan.confirmed_book.title}
                  </Link>
                  . It&apos;s in your library.
                </span>
              </div>
            ) : (
              verdict && (
                <h1 className={clsx("mb-6 flex items-start gap-3 text-2xl sm:text-3xl", verdict.tone)}>
                  <verdict.icon className="mt-1 h-7 w-7 shrink-0" aria-hidden />
                  <span className="text-ink">{verdict.title}</span>
                </h1>
              )
            )}

            {best && (
              <div className="panel-lux flex flex-col gap-6 p-6 sm:flex-row">
                <motion.div
                  className="mx-auto shrink-0 sm:mx-0"
                  style={{ perspective: 900 }}
                  initial={{ opacity: 0, rotateY: 160, scale: 0.8 }}
                  animate={{ opacity: 1, rotateY: 0, scale: 1 }}
                  transition={{ type: "spring", stiffness: 70, damping: 14 }}
                >
                  <Book3D book={best.book} width={140} restY={-22} mode="tilt" />
                </motion.div>
                <div className="min-w-0 flex-1">
                  <Link href={`/books/${best.book.id}`} className="font-serif text-2xl text-ink hover:underline">
                    {best.book.title}
                  </Link>
                  <p className="text-charcoal-400">
                    {authorsOf(best.book)}
                    {best.book.publication_year ? `, ${best.book.publication_year}` : ""}
                  </p>
                  <div className="mt-4 flex flex-wrap items-center gap-4">
                    <ConfidenceRing value={best.confidence} />
                    {best.isbn_match && <Badge tone="ai">ISBN match</Badge>}
                  </div>
                  <ul className="mt-4 space-y-1 text-sm text-charcoal">
                    {best.evidence.map((e) => (
                      <li key={e} className="flex gap-2">
                        <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-charcoal-400" aria-hidden />
                        {e}
                      </li>
                    ))}
                  </ul>
                  {!settled && (
                    <div className="mt-5 flex flex-wrap gap-2">
                      <Button loading={busy === "confirm-" + best.book.id} onClick={() => confirm(best.book)}>
                        Yes, add to my library
                      </Button>
                      <Button variant="secondary" onClick={() => setPicker(true)}>
                        It&apos;s a different book
                      </Button>
                      {scan.confirmation_status !== "rejected" && (
                        <Button variant="ghost" loading={busy === "reject"} onClick={() => act("reject", () => api<Scan>(`/scanner/history/${id}/reject`, { method: "POST" }), "Marked as not a match")}>
                          None of these
                        </Button>
                      )}
                    </div>
                  )}
                </div>
              </div>
            )}

            {!best && (
              <div className="panel p-6">
                <p className="text-charcoal">Nothing in the catalog matched strongly enough. That usually means the book isn&apos;t in the catalog yet, or the photo hid the cover.</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button variant="secondary" onClick={() => setPicker(true)}>
                    Search the catalog
                  </Button>
                  <ButtonLink href="/scan" variant="ghost">
                    Try another photo
                  </ButtonLink>
                </div>
              </div>
            )}

            {alts.length > 0 && (
              <div className="mt-8">
                <h2 className="mb-3 text-lg">Other possibilities</h2>
                <ul className="divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white">
                  {alts.map((c) => (
                    <li key={c.book.id} className="flex items-center gap-4 p-3">
                      <BookCover book={c.book} className="w-10 shrink-0" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-serif text-ink">{c.book.title}</p>
                        <p className="truncate text-xs text-charcoal-400">{authorsOf(c.book)}</p>
                      </div>
                      <Confidence value={c.confidence} />
                      {!settled && (
                        <Button size="sm" variant="secondary" loading={busy === "confirm-" + c.book.id} onClick={() => confirm(c.book)}>
                          This one
                        </Button>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <details className="mt-10 rounded-xl border border-paper-200 bg-white p-5 text-sm">
              <summary className="cursor-pointer font-medium text-ink">How this result was produced</summary>
              <div className="mt-4 grid gap-6 md:grid-cols-2">
                <div>
                  <h3 className="mb-2 font-sans text-sm font-semibold text-ink">Pipeline stages</h3>
                  <table className="w-full text-left text-xs">
                    <tbody>
                      {scan.details?.stages?.map((s) => (
                        <tr key={s.stage} className="border-b border-paper-200 last:border-0">
                          <td className="py-1.5 pr-3">{STAGE_LABELS[s.stage] ?? s.stage}</td>
                          <td className="py-1.5 text-right tabular-nums text-charcoal-400">{Math.round(s.ms)} ms</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="mt-3 text-xs text-charcoal-400">
                    Image model {scan.details?.image_model}, pipeline {scan.pipeline_version}. Cover outline {scan.details?.cover_detected ? "found and straightened" : "not found; whole photo used"}.
                  </p>
                </div>
                <div>
                  <h3 className="mb-2 font-sans text-sm font-semibold text-ink">Text read from the cover</h3>
                  {scan.details?.ocr?.available === false ? (
                    <p className="text-xs text-charcoal-400">OCR isn&apos;t installed on this server, so only visual matching was used.</p>
                  ) : scan.ocr_text ? (
                    <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded-lg bg-paper p-3 font-sans text-xs text-charcoal">{scan.ocr_text}</pre>
                  ) : (
                    <p className="text-xs text-charcoal-400">No readable text found.</p>
                  )}
                  {!!scan.details?.ocr?.isbns?.length && <p className="mt-2 text-xs">Valid ISBNs found: {scan.details.ocr.isbns.join(", ")}</p>}
                </div>
              </div>
            </details>
          </>
        )}
      </section>
      <BookPicker
        open={picker}
        onClose={() => setPicker(false)}
        onPick={(b) => {
          setPicker(false);
          void confirm(b);
        }}
      />
    </div>
  );
}
