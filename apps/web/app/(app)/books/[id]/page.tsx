"use client";

import Link from "next/link";
import { use, useState } from "react";
import { FolderPlus, Flag } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { BookTile } from "@/components/books/BookCover";
import { motion } from "framer-motion";
import { Book3D } from "@/components/fx/Book3D";
import { clothFor, useCoverColor } from "@/components/fx/useCoverColor";
import { Button } from "@/components/ui/Button";
import { TextArea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { ErrorState, Skeleton, SkeletonShelf } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { LibraryControls, StarRating } from "@/features/books/LibraryControls";
import { relativeTime } from "@/lib/format";
import type { BookDetail, Recommendation } from "@/types";

function BookStage({ book }: { book: BookDetail }) {
  const color = useCoverColor(book.cover_url, clothFor(book.title));
  return (
    <div className="relative flex flex-col items-center">
      <div className="absolute inset-x-0 top-6 h-[300px] rounded-full opacity-60 blur-3xl" style={{ background: color }} aria-hidden />
      <motion.div className="relative pt-4" initial={{ opacity: 0, y: 30, rotateY: -60 }} animate={{ opacity: 1, y: 0, rotateY: 0 }} transition={{ type: "spring", stiffness: 70, damping: 14 }} style={{ perspective: 1000 }}>
        <Book3D book={book} width={210} mode="drag" restY={-24} restX={6} float priority />
      </motion.div>
      <p className="relative mt-8 text-xs text-charcoal-400">Drag to turn the book</p>
    </div>
  );
}

interface Review { id: string; body: string; author: string; rating: number | null; created_at: string }
interface Collection { id: string; name: string; book_count: number }

export default function BookPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const toast = useToast();
  const { data: book, error, loading, reload, setData } = useApi<BookDetail>(`/books/${id}`);
  const similar = useApi<{ items: Recommendation[] }>(`/recommendations/similar/${id}`, { limit: 6 });
  const reviews = useApi<{ items: Review[]; total: number }>(`/books/${id}/reviews`);
  const [review, setReview] = useState("");
  const [savingReview, setSavingReview] = useState(false);
  const [colOpen, setColOpen] = useState(false);
  const [reportId, setReportId] = useState<string | null>(null);
  const [reportReason, setReportReason] = useState("");
  const cols = useApi<Collection[]>(colOpen ? "/collections" : null);

  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading || !book)
    return (
      <div className="grid gap-10 md:grid-cols-[240px_1fr]">
        <Skeleton className="aspect-[2/3] w-full" />
        <div className="space-y-3">
          <Skeleton className="h-10 w-2/3" />
          <Skeleton className="h-5 w-1/3" />
          <Skeleton className="h-32 w-full" />
        </div>
      </div>
    );

  const facts: [string, React.ReactNode][] = [
    ["Published", book.published_date ?? book.publication_year],
    ["Publisher", book.publisher],
    ["Pages", book.page_count],
    ["Language", book.language?.toUpperCase()],
    ["ISBN-13", book.isbn_13],
    ["ISBN-10", book.isbn_10],
    ["Rating from source", book.average_rating != null ? `${book.average_rating} (${book.ratings_count ?? 0} ratings)` : null],
    ["ShelfScanner readers", book.community_rating.count ? `${book.community_rating.average} from ${book.community_rating.count} ratings` : null],
  ];

  return (
    <article className="space-y-14">
      <div className="grid gap-12 md:grid-cols-[300px_1fr]">
        <BookStage book={book} />
        <div className="min-w-0">
          <h1 className="text-3xl leading-tight sm:text-4xl">{book.title}</h1>
          {book.subtitle && <p className="mt-1 font-serif text-xl text-charcoal-400">{book.subtitle}</p>}
          <p className="mt-3 text-lg">
            {book.authors.map((a, i) => (
              <span key={a.id}>
                {i > 0 && ", "}
                <Link href={`/discover?author=${a.id}`} className="link">
                  {a.name}
                </Link>
              </span>
            ))}
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {book.genres.map((g) => (
              <Link key={g} href={`/discover?genre=${encodeURIComponent(g.toLowerCase().replace(/[^a-z0-9]+/g, "-"))}`} className="rounded-full border border-paper-300 px-3 py-1 text-xs text-charcoal hover:border-cloth">
                {g}
              </Link>
            ))}
          </div>
          <div className="mt-7">
            <LibraryControls book={book} onChange={(my) => setData({ ...book, my })} />
          </div>
          <Button variant="ghost" size="sm" className="mt-3 -ml-3" onClick={() => setColOpen(true)}>
            <FolderPlus className="h-4 w-4" aria-hidden /> Add to a collection
          </Button>
          {book.description && <p className="mt-6 max-w-[68ch] font-serif text-[17px] leading-[1.7] text-charcoal">{book.description}</p>}
          <dl className="mt-8 grid max-w-xl grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
            {facts.filter(([, v]) => v != null && v !== "").map(([k, v]) => (
              <div key={k} className="contents">
                <dt className="text-charcoal-400">{k}</dt>
                <dd className="text-charcoal">{v}</dd>
              </div>
            ))}
          </dl>
          {book.attribution && <p className="mt-5 text-xs text-charcoal-400">{book.attribution}</p>}
        </div>
      </div>

      <section>
        <h2 className="mb-5 text-xl">Similar books</h2>
        {similar.loading ? (
          <SkeletonShelf />
        ) : !similar.data?.items.length ? (
          <p className="text-sm text-charcoal-400">No similar books in the catalog yet.</p>
        ) : (
          <div className="grid grid-cols-2 gap-5 sm:grid-cols-3 lg:grid-cols-6">
            {similar.data.items.map((r) => (
              <BookTile key={r.book.id} book={r.book} meta={r.reasons[0] && <p className="line-clamp-2 text-xs text-charcoal-400">{r.reasons[0]}</p>} />
            ))}
          </div>
        )}
      </section>

      <section className="max-w-2xl">
        <h2 className="mb-4 text-xl">Reader notes</h2>
        <form
          className="mb-6 space-y-2"
          onSubmit={async (e) => {
            e.preventDefault();
            if (review.trim().length < 3) return;
            setSavingReview(true);
            try {
              await api(`/books/${id}/reviews`, { method: "POST", body: { body: review.trim() } });
              setReview("");
              toast("Review posted");
              void reviews.reload();
            } catch (err) {
              toast(errorMessage(err), "error");
            } finally {
              setSavingReview(false);
            }
          }}
        >
          <TextArea label="Write a public review" value={review} onChange={(e) => setReview(e.target.value)} maxLength={5000} placeholder="What stayed with you?" />
          <Button type="submit" size="sm" loading={savingReview} disabled={review.trim().length < 3}>
            Post review
          </Button>
        </form>
        {reviews.data?.items.length ? (
          <ul className="divide-y divide-paper-200">
            {reviews.data.items.map((r) => (
              <li key={r.id} className="py-4">
                <div className="flex items-center gap-3 text-sm">
                  <span className="font-medium text-ink">{r.author}</span>
                  {r.rating && <StarRating value={r.rating} size="sm" />}
                  <span className="text-xs text-charcoal-400">{relativeTime(r.created_at)}</span>
                  <button
                    className="ml-auto text-charcoal-400 hover:text-danger"
                    aria-label={`Report review by ${r.author}`}
                    onClick={() => {
                      setReportReason("");
                      setReportId(r.id);
                    }}
                  >
                    <Flag className="h-4 w-4" />
                  </button>
                </div>
                <p className="mt-1.5 whitespace-pre-line text-[15px] text-charcoal">{r.body}</p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-charcoal-400">No reviews yet.</p>
        )}
      </section>

      <Modal
        open={!!reportId}
        onClose={() => setReportId(null)}
        title="Report this review"
        footer={
          <>
            <Button variant="secondary" onClick={() => setReportId(null)}>
              Cancel
            </Button>
            <Button
              disabled={reportReason.trim().length < 3}
              onClick={async () => {
                try {
                  await api(`/reviews/${reportId}/report`, { method: "POST", body: { reason: reportReason.trim() } });
                  toast("Report sent to moderators");
                  setReportId(null);
                } catch (e) {
                  toast(errorMessage(e), "error");
                }
              }}
            >
              Send report
            </Button>
          </>
        }
      >
        <TextArea label="What's wrong with it?" value={reportReason} onChange={(e) => setReportReason(e.target.value)} maxLength={500} />
      </Modal>

      <Modal open={colOpen} onClose={() => setColOpen(false)} title="Add to a collection">
        {cols.loading ? (
          <Skeleton className="h-24 w-full" />
        ) : !cols.data?.length ? (
          <p className="text-sm text-charcoal-400">
            You don&apos;t have any collections.{" "}
            <Link href="/collections" className="link">
              Create one
            </Link>
          </p>
        ) : (
          <ul className="divide-y divide-paper-200">
            {cols.data.map((c) => (
              <li key={c.id}>
                <button
                  className="flex w-full justify-between py-3 text-left hover:text-cloth"
                  onClick={async () => {
                    try {
                      await api(`/collections/${c.id}/books`, { method: "POST", body: { book_id: id } });
                      toast(`Added to ${c.name}`);
                      setColOpen(false);
                    } catch (e) {
                      toast(errorMessage(e), "error");
                    }
                  }}
                >
                  <span>{c.name}</span>
                  <span className="text-sm text-charcoal-400">{c.book_count} books</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Modal>
    </article>
  );
}
