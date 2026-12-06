"use client";

import Link from "next/link";
import { useState } from "react";
import { RefreshCw, Sparkles } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { Book3D } from "@/components/fx/Book3D";
import { TiltCard } from "@/components/fx/Effects";
import { Button, ButtonLink } from "@/components/ui/Button";
import { EmptyState, ErrorState, PageHeader, SkeletonList } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { authorsOf, relativeTime } from "@/lib/format";
import type { Recommendation } from "@/types";

interface Recs { algorithm: "hybrid" | "content" | "popular"; generated_at: string | null; items: Recommendation[] }

export default function RecommendationsPage() {
  const toast = useToast();
  const { data, error, loading, reload, setData } = useApi<Recs>("/recommendations", { limit: 24 });
  const [refreshing, setRefreshing] = useState(false);

  async function refresh() {
    setRefreshing(true);
    try {
      setData(await api<Recs>("/recommendations", { query: { limit: 24, refresh: true } }));
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setRefreshing(false);
    }
  }
  async function want(id: string, title: string) {
    try {
      await api("/library", { method: "POST", body: { book_id: id, status: "want_to_read" } });
      toast(`Added “${title}” to Want to read`);
      setData(data && { ...data, items: data.items.filter((r) => r.book.id !== id) });
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  }

  return (
    <>
      <PageHeader
        title="Picked for you"
        description={
          data
            ? data.algorithm === "hybrid"
              ? "Based on your library and on what readers with similar libraries enjoyed."
              : data.algorithm === "popular"
                ? "Popular with other readers. Set your preferences or add books to get suggestions picked for you."
                : "Based on your preferences and the books in your library. Suggestions get more personal as more people use ShelfScanner."
            : undefined
        }
        actions={
          <Button variant="secondary" loading={refreshing} onClick={refresh}>
            <RefreshCw className="h-4 w-4" aria-hidden /> Refresh
          </Button>
        }
      />
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading ? (
        <SkeletonList rows={6} />
      ) : !data?.items.length ? (
        <EmptyState icon={<Sparkles className="h-6 w-6" />} title="Not enough to go on yet" body="Choose a few favourite genres or add books you've read." action={<ButtonLink href="/onboarding">Set preferences</ButtonLink>} />
      ) : (
        <>
          {data.generated_at && <p className="mb-4 text-xs text-charcoal-400">Updated {relativeTime(data.generated_at)}</p>}
          <ul className="grid gap-4 md:grid-cols-2">
            {data.items.map((r) => (
              <li key={r.book.id}>
                <TiltCard max={5} className="panel-lux flex h-full gap-5 p-5">
                <Link href={`/books/${r.book.id}`} className="shrink-0 pt-1" aria-label={r.book.title}>
                  <Book3D book={r.book} width={84} restY={-26} mode="tilt" shadow={false} />
                </Link>
                <div className="min-w-0 flex-1">
                  <Link href={`/books/${r.book.id}`} className="font-serif text-lg leading-snug text-ink hover:underline">
                    {r.book.title}
                  </Link>
                  <p className="text-sm text-charcoal-400">{authorsOf(r.book)}</p>
                  <ul className="mt-2 space-y-0.5 text-sm text-cloth-600">
                    {r.reasons.slice(0, 3).map((x) => (
                      <li key={x}>{x}</li>
                    ))}
                  </ul>
                  <div className="mt-3 flex items-center gap-3">
                    <Button size="sm" variant="secondary" onClick={() => want(r.book.id, r.book.title)}>
                      Want to read
                    </Button>
                    <span className="text-xs tabular-nums text-charcoal-400" title="Relative match score (higher is a stronger match)">
                      Match {(r.score * 100).toFixed(0)}
                    </span>
                  </div>
                </div>
                </TiltCard>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}
