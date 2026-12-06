"use client";

import { useState } from "react";
import { Heart, Star } from "lucide-react";
import clsx from "clsx";
import { api, errorMessage } from "@/lib/api";
import { STATUS_LABEL } from "@/lib/format";
import { useToast } from "@/components/ui/Toast";
import { Button } from "@/components/ui/Button";
import type { BookDetail, ReadingStatus } from "@/types";

export function StarRating({ value, onChange, size = "md" }: { value: number | null; onChange?: (v: number) => void; size?: "sm" | "md" }) {
  const [hover, setHover] = useState<number | null>(null);
  const shown = hover ?? value ?? 0;
  return (
    <div className="flex" role={onChange ? "radiogroup" : "img"} aria-label={value ? `Rated ${value} of 5` : "Not rated"}>
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          disabled={!onChange}
          onMouseEnter={() => onChange && setHover(n)}
          onMouseLeave={() => setHover(null)}
          onClick={() => onChange?.(n)}
          role={onChange ? "radio" : undefined}
          aria-checked={onChange ? value === n : undefined}
          aria-label={`${n} star${n > 1 ? "s" : ""}`}
          className="p-0.5 disabled:cursor-default"
        >
          <Star className={clsx(size === "sm" ? "h-4 w-4" : "h-5 w-5", n <= shown ? "fill-brass text-brass" : "text-paper-300")} />
        </button>
      ))}
    </div>
  );
}

/** Status / favorite / rating controls for a book detail page. Owns the optimistic state. */
export function LibraryControls({ book, onChange }: { book: BookDetail; onChange: (my: NonNullable<BookDetail["my"]>) => void }) {
  const toast = useToast();
  const my = book.my!;
  const [busy, setBusy] = useState(false);

  async function setStatus(status: ReadingStatus) {
    setBusy(true);
    try {
      if (my.status) await api(`/library/${book.id}`, { method: "PATCH", body: { status } });
      else await api(`/library`, { method: "POST", body: { book_id: book.id, status } });
      onChange({ ...my, status });
      toast(my.status ? `Moved to ${STATUS_LABEL[status]}` : `Added to ${STATUS_LABEL[status]}`);
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setBusy(false);
    }
  }
  async function remove() {
    setBusy(true);
    try {
      await api(`/library/${book.id}`, { method: "DELETE" });
      onChange({ ...my, status: null, progress_percent: null, current_page: null });
      toast("Removed from your library");
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setBusy(false);
    }
  }
  async function toggleFavorite() {
    const next = !my.favorite;
    onChange({ ...my, favorite: next });
    try {
      await api(`/favorites/${book.id}`, { method: next ? "PUT" : "DELETE" });
    } catch (e) {
      onChange({ ...my, favorite: !next });
      toast(errorMessage(e), "error");
    }
  }
  async function rate(r: number) {
    onChange({ ...my, rating: r });
    try {
      await api(`/books/${book.id}/rating`, { method: "PUT", body: { rating: r } });
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Reading status">
        {(Object.keys(STATUS_LABEL) as ReadingStatus[]).map((s) => (
          <Button key={s} size="sm" variant={my.status === s ? "primary" : "secondary"} aria-pressed={my.status === s} disabled={busy} onClick={() => my.status !== s && setStatus(s)}>
            {STATUS_LABEL[s]}
          </Button>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-4">
        <button onClick={toggleFavorite} aria-pressed={my.favorite} className="flex items-center gap-1.5 text-sm text-charcoal hover:text-ink">
          <Heart className={clsx("h-5 w-5", my.favorite ? "fill-danger text-danger" : "text-charcoal-400")} aria-hidden />
          {my.favorite ? "Favorite" : "Add to favorites"}
        </button>
        <div className="flex items-center gap-2 text-sm">
          <span className="text-charcoal-400">Your rating</span>
          <StarRating value={my.rating} onChange={rate} />
        </div>
        {my.status && (
          <button onClick={remove} disabled={busy} className="text-sm text-charcoal-400 underline-offset-4 hover:text-danger hover:underline">
            Remove from library
          </button>
        )}
      </div>
    </div>
  );
}
