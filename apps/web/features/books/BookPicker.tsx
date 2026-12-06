"use client";

import { useState } from "react";
import { Search } from "lucide-react";
import { useApi, useDebounced } from "@/hooks/useApi";
import { Modal } from "@/components/ui/Modal";
import { SkeletonList } from "@/components/ui/States";
import { BookCover } from "@/components/books/BookCover";
import { authorsOf } from "@/lib/format";
import type { BookCard, Paged } from "@/types";

/** Search-the-catalog dialog used to correct a scan or add a book to a collection. */
export function BookPicker({ open, onClose, onPick, title = "Find the right book" }: { open: boolean; onClose: () => void; onPick: (b: BookCard) => void; title?: string }) {
  const [q, setQ] = useState("");
  const dq = useDebounced(q, 250);
  const { data, loading } = useApi<Paged<BookCard>>(open && dq.trim().length >= 2 ? "/books" : null, { q: dq, size: 8, sort: "relevance" });
  return (
    <Modal open={open} onClose={onClose} title={title}>
      <div className="relative">
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-400" aria-hidden />
        <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Title, author or ISBN" className="field-input pl-9" aria-label="Search the catalog" />
      </div>
      <div className="mt-4 min-h-[120px]">
        {dq.trim().length < 2 ? (
          <p className="text-sm text-charcoal-400">Type at least two characters.</p>
        ) : loading ? (
          <SkeletonList rows={3} />
        ) : !data?.items.length ? (
          <p className="text-sm text-charcoal-400">No books match &ldquo;{dq}&rdquo;. If it isn&apos;t in the catalog yet, an administrator can import it by ISBN.</p>
        ) : (
          <ul className="divide-y divide-paper-200">
            {data.items.map((b) => (
              <li key={b.id}>
                <button onClick={() => onPick(b)} className="flex w-full items-center gap-3 py-2.5 text-left hover:bg-paper">
                  <BookCover book={b} className="w-10 shrink-0" />
                  <span className="min-w-0">
                    <span className="block truncate font-serif text-ink">{b.title}</span>
                    <span className="block truncate text-xs text-charcoal-400">{authorsOf(b)}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  );
}
