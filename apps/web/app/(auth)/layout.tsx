"use client";

import { Logo } from "@/components/layout/Logo";
import { Aurora } from "@/components/fx/Effects";
import { Book3D } from "@/components/fx/Book3D";
import { useApi } from "@/hooks/useApi";
import type { BookCard, Paged } from "@/types";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  const { data } = useApi<Paged<BookCard>>("/books", { sort: "newest", size: 6 });
  const books = (data?.items ?? []).filter((b) => b.cover_url).slice(0, 3);
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_1.1fr]">
      <aside className="dark-surface relative hidden flex-col justify-between overflow-hidden bg-ink-900 p-10 text-white lg:flex">
        <Aurora />
        <div className="relative">
          <Logo dark />
        </div>
        <div className="relative flex h-[340px] items-end justify-center gap-4" aria-hidden>
          {books.map((b, i) => (
            <div key={b.id} style={{ transform: `translateY(${[20, -10, 30][i]}px)` }}>
              <Book3D book={b} width={[130, 160, 120][i]} restY={[-34, -18, -40][i]} restX={6} float mode="tilt" />
            </div>
          ))}
        </div>
        <div className="relative">
          <blockquote className="max-w-md font-serif text-[1.6rem] leading-snug text-paper">
            A library is a record of what you&apos;ve been curious about. Keep it somewhere you&apos;ll actually look.
          </blockquote>
          <p className="mt-4 text-sm text-ink-300">Scans, notes and reading history stay private to your account.</p>
        </div>
      </aside>
      <main id="main" className="flex flex-col px-5 py-8 sm:px-10">
        <div className="lg:hidden">
          <Logo />
        </div>
        <div className="mx-auto flex w-full max-w-[420px] flex-1 flex-col justify-center py-10">{children}</div>
      </main>
    </div>
  );
}
