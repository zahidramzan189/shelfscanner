"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import clsx from "clsx";
import { Search as SearchIcon, X } from "lucide-react";
import { api } from "@/lib/api";
import { useApi, useDebounced } from "@/hooks/useApi";
import { BookRow } from "@/components/books/BookCover";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Field";
import { EmptyState, ErrorState, PageHeader, Pagination, SkeletonList } from "@/components/ui/States";
import type { BookCard, Paged } from "@/types";

type Mode = "keyword" | "semantic";
interface Result extends Paged<BookCard & { similarity?: number }> { mode: Mode; model?: string }
interface Suggestion { type: "book" | "author"; id: string; label: string }
interface HistoryItem { id: string; query: string; mode: Mode; results_count: number }

function SearchView() {
  const params = useSearchParams();
  const router = useRouter();
  const q = params.get("q") ?? "";
  const mode = (params.get("mode") as Mode) || (q.split(" ").length > 3 ? "semantic" : "keyword");
  const genre = params.get("genre") ?? "";
  const language = params.get("language") ?? "";
  const yearFrom = params.get("year_from") ?? "";
  const yearTo = params.get("year_to") ?? "";
  const [input, setInput] = useState(q);
  const [page, setPage] = useState(1);
  const [focused, setFocused] = useState(false);
  const dInput = useDebounced(input, 200);
  useEffect(() => setInput(q), [q]);
  useEffect(() => setPage(1), [q, mode, genre, language, yearFrom, yearTo]);

  const filters = { genre, language, year_from: yearFrom, year_to: yearTo, page, size: 15 };
  const results = useApi<Result>(q.length >= 2 || (mode === "keyword" && q) ? (mode === "semantic" ? "/search/semantic" : "/search") : null, { q, ...filters });
  const suggestions = useApi<Suggestion[]>(focused && dInput.length >= 2 ? "/search/suggestions" : null, { q: dInput });
  const history = useApi<HistoryItem[]>("/search/history");
  const genres = useApi<{ name: string; slug: string }[]>("/genres");

  const go = (next: Record<string, string>) => {
    const p = new URLSearchParams(params.toString());
    for (const [k, v] of Object.entries(next)) v ? p.set(k, v) : p.delete(k);
    router.push(`/search?${p.toString()}`);
  };

  return (
    <>
      <PageHeader title="Search" description="Find books by title, author or ISBN, or describe what you're in the mood for." />
      <form
        role="search"
        className="relative"
        onSubmit={(e) => {
          e.preventDefault();
          setFocused(false);
          go({ q: input.trim() });
        }}
      >
        <SearchIcon className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-charcoal-400" aria-hidden />
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => setTimeout(() => setFocused(false), 150)}
          placeholder={mode === "semantic" ? "e.g. novels about artificial minds and what makes us human" : "Title, author or ISBN"}
          className="field-input h-14 pl-12 pr-28 text-base"
          aria-label="Search query"
          autoComplete="off"
        />
        <Button type="submit" className="absolute right-2 top-2">
          Search
        </Button>
        {focused && !!suggestions.data?.length && (
          <ul className="absolute z-20 mt-1 w-full overflow-hidden rounded-xl border border-paper-200 bg-white shadow-panel" role="listbox">
            {suggestions.data.map((s) => (
              <li key={s.type + s.id}>
                <button type="button" className="flex w-full items-center justify-between px-4 py-2.5 text-left text-sm hover:bg-paper" onMouseDown={() => router.push(s.type === "book" ? `/books/${s.id}` : `/discover?author=${s.id}`)}>
                  <span>{s.label}</span>
                  <span className="text-xs text-charcoal-400">{s.type === "book" ? "Book" : "Author"}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </form>

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <div className="inline-flex rounded-lg border border-paper-300 bg-white p-0.5" role="radiogroup" aria-label="Search mode">
          {(["keyword", "semantic"] as Mode[]).map((m) => (
            <button key={m} role="radio" aria-checked={mode === m} onClick={() => go({ mode: m })} className={clsx("rounded-md px-3 py-1.5 text-sm", mode === m ? "bg-ink text-white" : "text-charcoal")}>
              {m === "keyword" ? "Titles and authors" : "By meaning"}
            </button>
          ))}
        </div>
        <Select value={genre} onChange={(e) => go({ genre: e.target.value })} aria-label="Genre" className="w-44">
          <option value="">Any genre</option>
          {genres.data?.map((g) => (
            <option key={g.slug} value={g.slug}>
              {g.name}
            </option>
          ))}
        </Select>
        <Select value={language} onChange={(e) => go({ language: e.target.value })} aria-label="Language" className="w-44">
          <option value="">Any language</option>
          <option value="en">English</option>
          <option value="es">Spanish</option>
          <option value="fr">French</option>
          <option value="de">German</option>
          <option value="ur">Urdu</option>
        </Select>
        <input type="number" value={yearFrom} onChange={(e) => go({ year_from: e.target.value })} placeholder="From year" aria-label="Published from year" className="field-input w-28" />
        <input type="number" value={yearTo} onChange={(e) => go({ year_to: e.target.value })} placeholder="To year" aria-label="Published to year" className="field-input w-28" />
      </div>

      <div className="mt-8">
        {!q ? (
          history.data?.length ? (
            <div>
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-lg">Recent searches</h2>
                <button className="text-sm text-charcoal-400 hover:text-danger" onClick={async () => { await api("/search/history", { method: "DELETE" }); void history.reload(); }}>
                  Clear
                </button>
              </div>
              <div className="flex flex-wrap gap-2">
                {history.data.slice(0, 12).map((h) => (
                  <button key={h.id} onClick={() => go({ q: h.query, mode: h.mode })} className="rounded-full border border-paper-300 bg-white px-3 py-1.5 text-sm hover:border-cloth">
                    {h.query}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <EmptyState icon={<SearchIcon className="h-6 w-6" />} title="Start with a title, a name, or a feeling" body="Switch to “By meaning” to describe themes, settings or moods." />
          )
        ) : results.error ? (
          <ErrorState error={results.error} onRetry={results.reload} />
        ) : results.loading && !results.data ? (
          <SkeletonList rows={5} />
        ) : !results.data?.items.length ? (
          <EmptyState icon={<X className="h-6 w-6" />} title={`No results for “${q}”`} body={mode === "keyword" ? "Try searching by meaning, or loosen the filters." : "Try different words or remove filters."} action={mode === "keyword" ? <Button variant="secondary" onClick={() => go({ mode: "semantic" })}>Search by meaning</Button> : undefined} />
        ) : (
          <>
            <p className="mb-2 text-sm text-charcoal-400">
              {results.data.total} {results.data.total === 1 ? "book" : "books"}
              {results.data.mode === "semantic" && results.data.model ? `, ranked by similarity (${results.data.model})` : ""}
            </p>
            <div className="divide-y divide-paper-200">
              {results.data.items.map((b) => (
                <BookRow key={b.id} book={b} right={b.similarity != null ? <span className="text-xs tabular-nums text-charcoal-400" title="Cosine similarity to your query">{b.similarity.toFixed(2)}</span> : undefined}>
                  {!!b.genres.length && <p className="mt-1 text-xs text-charcoal-400">{b.genres.join(", ")}</p>}
                </BookRow>
              ))}
            </div>
            <Pagination page={page} size={15} total={results.data.total} onPage={setPage} />
          </>
        )}
      </div>
    </>
  );
}

export default function SearchPage() {
  return (
    <Suspense>
      <SearchView />
    </Suspense>
  );
}
