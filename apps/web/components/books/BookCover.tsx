import clsx from "clsx";
import Link from "next/link";
import { TiltCard } from "@/components/fx/Effects";
import type { BookCard } from "@/types";
import { authorsOf } from "@/lib/format";

/** Deterministic cloth colour for books without a cover image. */
function clothFor(title: string): string {
  const palette = ["#14213D", "#1F6F5C", "#5B2A3A", "#3A4A2B", "#2B3D66", "#6B4E23", "#24272E"];
  let h = 0;
  for (const c of title) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return palette[h % palette.length];
}

export function BookCover({ book, className, priority }: { book: Pick<BookCard, "title" | "cover_url" | "thumbnail_url"> & { authors: { name: string }[] }; className?: string; priority?: boolean }) {
  const src = book.thumbnail_url ?? book.cover_url;
  return (
    <div className={clsx("relative aspect-[2/3] overflow-hidden rounded-book bg-paper-200 shadow-book", className)}>
      {src ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={src} alt={`Cover of ${book.title}`} className="h-full w-full object-cover" loading={priority ? "eager" : "lazy"} decoding="async" />
      ) : (
        <div className="flex h-full flex-col justify-between p-3 text-white" style={{ background: clothFor(book.title) }}>
          <span className="font-serif text-sm leading-snug">{book.title}</span>
          <span className="text-[11px] opacity-75">{authorsOf(book)}</span>
        </div>
      )}
      {/* spine highlight */}
      <span className="pointer-events-none absolute inset-y-0 left-0 w-[6px] bg-gradient-to-r from-black/25 to-transparent" aria-hidden />
    </div>
  );
}

export function BookTile({ book, meta, href }: { book: BookCard; meta?: React.ReactNode; href?: string }) {
  return (
    <Link href={href ?? `/books/${book.id}`} className="group block focus-visible:outline-offset-4">
      <TiltCard max={12} className="rounded-book transition-transform duration-300 group-hover:-translate-y-1.5">
        <BookCover book={book} className="transition-shadow duration-300 group-hover:shadow-[0_24px_40px_-16px_rgba(20,33,61,.55)]" />
      </TiltCard>
      <div className="mt-2.5">
        <p className="line-clamp-2 font-serif text-[15px] leading-snug text-ink group-hover:underline">{book.title}</p>
        <p className="mt-0.5 line-clamp-1 text-xs text-charcoal-400">{authorsOf(book)}</p>
        {meta && <div className="mt-1.5">{meta}</div>}
      </div>
    </Link>
  );
}

export function BookRow({ book, right, children }: { book: BookCard; right?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <div className="flex gap-4 py-4">
      <Link href={`/books/${book.id}`} className="w-14 shrink-0 sm:w-16">
        <BookCover book={book} />
      </Link>
      <div className="min-w-0 flex-1">
        <Link href={`/books/${book.id}`} className="font-serif text-lg leading-snug text-ink hover:underline">
          {book.title}
        </Link>
        <p className="text-sm text-charcoal-400">
          {authorsOf(book)}
          {book.publication_year ? `, ${book.publication_year}` : ""}
        </p>
        {children}
      </div>
      {right && <div className="shrink-0">{right}</div>}
    </div>
  );
}
