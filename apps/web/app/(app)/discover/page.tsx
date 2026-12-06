"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import clsx from "clsx";
import { useApi } from "@/hooks/useApi";
import { BookTile } from "@/components/books/BookCover";
import { Select } from "@/components/ui/Field";
import { EmptyState, ErrorState, PageHeader, Pagination, SkeletonShelf } from "@/components/ui/States";
import type { BookCard, Paged } from "@/types";

interface Genre { name: string; slug: string; book_count: number }
interface Author { id: string; name: string; genres: string[]; books: BookCard[] }

function Discover() {
  const params = useSearchParams();
  const router = useRouter();
  const genre = params.get("genre") ?? "";
  const author = params.get("author") ?? "";
  const [sort, setSort] = useState("title");
  const [page, setPage] = useState(1);
  useEffect(() => setPage(1), [genre, author, sort]);
  const genres = useApi<Genre[]>("/genres");
  const authorInfo = useApi<Author>(author ? `/authors/${author}` : null);
  const books = useApi<Paged<BookCard>>("/books", { genre, author_id: author, sort, page, size: 24 });
  const setParam = (k: string, v: string) => {
    const p = new URLSearchParams(params.toString());
    if (v) p.set(k, v);
    else p.delete(k);
    router.push(`/discover?${p.toString()}`);
  };

  return (
    <>
      <PageHeader
        title={authorInfo.data ? authorInfo.data.name : "Browse the catalog"}
        description={authorInfo.data ? `${authorInfo.data.books.length} books in the catalog. Genres: ${authorInfo.data.genres.join(", ") || "none listed"}.` : "Explore by genre, or sort the whole catalog."}
        actions={
          <Select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort books">
            <option value="title">Title A–Z</option>
            <option value="year_desc">Newest publication</option>
            <option value="year_asc">Oldest publication</option>
            <option value="newest">Recently added</option>
          </Select>
        }
      />
      {author && (
        <button onClick={() => setParam("author", "")} className="link mb-5 text-sm">
          Show all authors
        </button>
      )}
      <div className="-mx-1 mb-8 flex gap-2 overflow-x-auto pb-2" aria-label="Genres">
        <button onClick={() => setParam("genre", "")} aria-pressed={!genre} className={clsx("whitespace-nowrap rounded-full border px-3.5 py-1.5 text-sm", !genre ? "border-ink bg-ink text-white" : "border-paper-300 hover:border-charcoal-400")}>
          All genres
        </button>
        {genres.data?.map((g) => (
          <button key={g.slug} onClick={() => setParam("genre", g.slug)} aria-pressed={genre === g.slug} className={clsx("whitespace-nowrap rounded-full border px-3.5 py-1.5 text-sm", genre === g.slug ? "border-ink bg-ink text-white" : "border-paper-300 hover:border-charcoal-400")}>
            {g.name} <span className="opacity-60">{g.book_count}</span>
          </button>
        ))}
      </div>
      {books.error ? (
        <ErrorState error={books.error} onRetry={books.reload} />
      ) : books.loading && !books.data ? (
        <SkeletonShelf count={12} />
      ) : !books.data?.items.length ? (
        <EmptyState title="No books here yet" body="Try another genre, or ask an administrator to add books." />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-x-5 gap-y-8 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
            {books.data.items.map((b) => (
              <BookTile key={b.id} book={b} meta={b.publication_year ? <p className="text-xs text-charcoal-400">{b.publication_year}</p> : undefined} />
            ))}
          </div>
          <Pagination page={page} size={24} total={books.data.total} onPage={setPage} />
        </>
      )}
    </>
  );
}

export default function DiscoverPage() {
  return (
    <Suspense>
      <Discover />
    </Suspense>
  );
}
