"use client";

import Link from "next/link";
import { Camera, Sparkles } from "lucide-react";
import { useApi } from "@/hooks/useApi";
import { useAuth } from "@/lib/auth";
import { ButtonLink } from "@/components/ui/Button";
import { Badge, EmptyState, ErrorState, Skeleton, SkeletonShelf } from "@/components/ui/States";
import { BookCover } from "@/components/books/BookCover";
import { motion } from "framer-motion";
import { Book3D } from "@/components/fx/Book3D";
import { Aurora, CountUp, stagger } from "@/components/fx/Effects";
import { Shelf3D } from "@/components/fx/Shelf3D";
import { GenreBars, WeeklyBars } from "@/components/charts/Charts";
import { authorsOf, relativeTime } from "@/lib/format";
import type { BookCard, Notification, Recommendation, UserStats } from "@/types";

interface Dashboard {
  stats: UserStats;
  currently_reading: { book: BookCard; progress_percent: number | null; current_page: number | null; page_count: number | null }[];
  recently_completed: { book: BookCard; finished_at: string }[];
  recent_scans: { id: string; created_at: string; recognition_status: string | null; confirmation_status: string; thumbnail_url: string | null; book: BookCard | null }[];
  favorites: BookCard[];
  recommendations: Recommendation[];
  notifications: Notification[];
}

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

export default function DashboardPage() {
  const { user } = useAuth();
  const { data, error, loading, reload } = useApi<Dashboard>("/users/me/dashboard");

  if (error) return <ErrorState error={error} onRetry={reload} />;
  const t = data?.stats.totals;
  const goal = data?.stats.yearly_goal;
  const heroBooks = (data?.currently_reading.length ? data.currently_reading.map((r) => r.book) : (data?.recommendations ?? []).map((r) => r.book))
    .filter((b) => b.cover_url)
    .slice(0, 3);

  return (
    <div className="space-y-12">
      {/* Hero band: greeting, live totals and a 3D stack of what you're reading */}
      <section className="dark-surface relative -mx-4 -mt-8 overflow-hidden bg-ink-900 px-6 pb-10 pt-10 text-white sm:-mx-6 sm:px-10 lg:mx-0 lg:mt-0 lg:rounded-3xl">
        <Aurora intensity={0.8} />
        <div className="relative grid items-center gap-8 lg:grid-cols-[1.3fr_1fr]">
          <div>
            <motion.h1 initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="font-serif text-3xl text-white sm:text-[2.6rem]">
              {greeting()}, {user?.full_name.split(" ")[0]}
            </motion.h1>
            <p className="mt-2 text-ink-300">
              {loading ? "Loading your shelf…" : t && t.library > 0 ? `${t.reading} in progress, ${t.completed} finished, ${t.want_to_read} waiting.` : "Your library is empty. Scan a book to start it."}
            </p>
            <motion.dl variants={stagger.container} initial="hidden" animate={loading ? "hidden" : "show"} className="mt-8 grid grid-cols-3 gap-3 sm:grid-cols-3" aria-label="Library totals">
              {[
                ["Scanned", t?.scanned ?? 0],
                ["In library", t?.library ?? 0],
                ["Finished", t?.completed ?? 0],
              ].map(([label, value]) => (
                <motion.div key={label as string} variants={stagger.item} className="glass px-4 py-3">
                  <dd className="font-serif text-3xl text-white">{loading ? "—" : <CountUp value={value as number} />}</dd>
                  <dt className="text-xs text-ink-300">{label}</dt>
                </motion.div>
              ))}
            </motion.dl>
            {goal?.target ? (
              <div className="mt-5 max-w-md">
                <div className="flex justify-between text-xs text-ink-300">
                  <span>{goal.year} goal</span>
                  <span className="tabular-nums">{goal.completed} of {goal.target} books</span>
                </div>
                <div className="mt-1.5 h-1.5 rounded-full bg-white/10" role="progressbar" aria-valuenow={goal.percent ?? 0} aria-valuemin={0} aria-valuemax={100} aria-label="Yearly goal">
                  <motion.div className="h-1.5 rounded-full bg-gradient-to-r from-[#1E9277] to-brass" initial={{ width: 0 }} animate={{ width: `${Math.min(100, goal.percent ?? 0)}%` }} transition={{ duration: 1.2, ease: [0.22, 1, 0.36, 1] }} />
                </div>
              </div>
            ) : null}
            <ButtonLink href="/scan" size="lg" variant="brass" className="shine mt-8">
              <Camera className="h-5 w-5" aria-hidden /> Scan a book
            </ButtonLink>
          </div>
          <div className="relative hidden h-[300px] items-center justify-center lg:flex" aria-hidden>
            {heroBooks.map((b, i) => (
              <motion.div
                key={b.id}
                className="absolute"
                initial={{ opacity: 0, y: 40, rotate: 0 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.2 + i * 0.12, type: "spring", stiffness: 90, damping: 14 }}
                style={{ x: (i - (heroBooks.length - 1) / 2) * 110, zIndex: i === 1 ? 3 : 1 }}
              >
                <Book3D book={b} width={i === 1 ? 150 : 120} restY={[-38, -20, -8][i] ?? -20} restX={6} float mode="tilt" />
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      <section>
        <div className="mb-4 flex items-baseline justify-between">
          <h2 className="text-xl">Currently reading</h2>
          <Link href="/reading" className="link text-sm">
            Log progress
          </Link>
        </div>
        {loading ? (
          <Skeleton className="h-28 w-full" />
        ) : data!.currently_reading.length === 0 ? (
          <EmptyState title="Nothing in progress" body="Mark a book as reading from your library to track pages here." action={<ButtonLink href="/library" variant="secondary">Open library</ButtonLink>} />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data!.currently_reading.map((r) => (
              <Link key={r.book.id} href={`/books/${r.book.id}`} className="panel-lux flex gap-4 p-4 transition-transform hover:-translate-y-0.5">
                <BookCover book={r.book} className="w-14 shrink-0" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-serif text-ink">{r.book.title}</p>
                  <p className="truncate text-xs text-charcoal-400">{authorsOf(r.book)}</p>
                  <div className="mt-3 h-1.5 rounded-full bg-paper-200" role="progressbar" aria-valuenow={r.progress_percent ?? 0} aria-valuemin={0} aria-valuemax={100} aria-label={`${r.book.title} progress`}>
                    <div className="h-1.5 rounded-full bg-cloth" style={{ width: `${r.progress_percent ?? 0}%` }} />
                  </div>
                  <p className="mt-1.5 text-xs text-charcoal-400">
                    {r.progress_percent != null ? `${Math.round(r.progress_percent)}%` : "Not started"}
                    {r.current_page && r.page_count ? `, page ${r.current_page} of ${r.page_count}` : ""}
                  </p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section>
        <div className="mb-4 flex items-baseline justify-between">
          <h2 className="flex items-center gap-2 text-xl">
            <Sparkles className="h-5 w-5 text-brass" aria-hidden /> Picked for you
          </h2>
          <Link href="/recommendations" className="link text-sm">
            See all
          </Link>
        </div>
        {loading ? (
          <SkeletonShelf />
        ) : data!.recommendations.length === 0 ? (
          <EmptyState title="No suggestions yet" body="Tell us a few genres you like, or add books to your library." action={<ButtonLink href="/onboarding" variant="secondary">Set preferences</ButtonLink>} />
        ) : (
          <Shelf3D
            books={data!.recommendations.slice(0, 8).map((r) => ({ ...r.book, reason: r.reasons[0] }))}
            width={112}
            caption={(b) => <p className="line-clamp-2 text-xs text-cloth-600">{(b as { reason?: string }).reason}</p>}
          />
        )}
      </section>

      <div className="grid gap-10 lg:grid-cols-[1.4fr_1fr]">
        <section>
          <h2 className="text-xl">Scanning activity</h2>
          <p className="mb-4 text-sm text-charcoal-400">Books scanned per week, last 90 days</p>
          {loading ? <Skeleton className="h-[200px] w-full" /> : t!.scanned === 0 ? <EmptyState title="No scans yet" body="Your weekly scanning chart appears after your first scan." /> : <WeeklyBars data={data!.stats.scans_per_day} name="Scans" />}
        </section>
        <section>
          <h2 className="text-xl">Your genres</h2>
          <p className="mb-4 text-sm text-charcoal-400">Books in your library by genre</p>
          {loading ? <Skeleton className="h-[200px] w-full" /> : data!.stats.favorite_genres.length === 0 ? <EmptyState title="No genres yet" body="Add books to see what you gravitate toward." /> : <GenreBars data={data!.stats.favorite_genres} />}
        </section>
      </div>

      <div className="grid gap-10 lg:grid-cols-2">
        <section>
          <div className="mb-3 flex items-baseline justify-between">
            <h2 className="text-xl">Recent scans</h2>
            <Link href="/history" className="link text-sm">
              History
            </Link>
          </div>
          {loading ? (
            <Skeleton className="h-40 w-full" />
          ) : data!.recent_scans.length === 0 ? (
            <EmptyState icon={<Camera className="h-6 w-6" />} title="Scan your first book" body="Photograph a cover and ShelfScanner will try to identify it." action={<ButtonLink href="/scan">Scan a book</ButtonLink>} />
          ) : (
            <ul className="divide-y divide-paper-200">
              {data!.recent_scans.map((s) => (
                <li key={s.id}>
                  <Link href={`/scan/${s.id}`} className="flex items-center gap-3 py-3 hover:bg-white/60">
                    {s.thumbnail_url ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={s.thumbnail_url} alt="" className="h-12 w-9 rounded object-cover" />
                    ) : (
                      <span className="h-12 w-9 rounded bg-paper-200" />
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium text-ink">{s.book?.title ?? "Not identified"}</p>
                      <p className="text-xs text-charcoal-400">{relativeTime(s.created_at)}</p>
                    </div>
                    <Badge tone={s.recognition_status === "confident" ? "good" : s.recognition_status === "possible" ? "warn" : "neutral"}>
                      {s.confirmation_status === "confirmed" || s.confirmation_status === "corrected" ? "Confirmed" : s.recognition_status ?? "Pending"}
                    </Badge>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section>
          <div className="mb-3 flex items-baseline justify-between">
            <h2 className="text-xl">Notifications</h2>
            <Link href="/notifications" className="link text-sm">
              All notifications
            </Link>
          </div>
          {loading ? (
            <Skeleton className="h-40 w-full" />
          ) : data!.notifications.length === 0 ? (
            <p className="text-sm text-charcoal-400">You&apos;re all caught up.</p>
          ) : (
            <ul className="divide-y divide-paper-200">
              {data!.notifications.map((n) => (
                <li key={n.id} className="py-3">
                  <Link href={n.link ?? "/notifications"} className="block">
                    <p className="flex items-center gap-2 text-sm font-medium text-ink">
                      {!n.read && <span className="h-2 w-2 rounded-full bg-cloth" aria-label="Unread" />}
                      {n.title}
                    </p>
                    <p className="line-clamp-1 text-sm text-charcoal-400">{n.body}</p>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
