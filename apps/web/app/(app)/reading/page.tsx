"use client";

import { useState } from "react";
import { Target } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { BookRow } from "@/components/books/BookCover";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { EmptyState, ErrorState, PageHeader, Skeleton, SkeletonList } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { DailyBars, MonthlyGoalChart } from "@/components/charts/Charts";
import type { LibraryEntry, Paged, UserStats } from "@/types";

function ProgressForm({ entry, onSaved }: { entry: LibraryEntry; onSaved: (e: LibraryEntry) => void }) {
  const toast = useToast();
  const [page, setPage] = useState(entry.current_page?.toString() ?? "");
  const [pct, setPct] = useState(entry.progress_percent?.toString() ?? "");
  const [saving, setSaving] = useState(false);
  const usePages = !!entry.page_count;
  return (
    <form
      className="mt-3 flex flex-wrap items-end gap-2"
      onSubmit={async (e) => {
        e.preventDefault();
        const body = usePages ? { current_page: Number(page) } : { progress_percent: Number(pct) };
        if (usePages ? !page || Number(page) < 0 || Number(page) > entry.page_count! : !pct || Number(pct) < 0 || Number(pct) > 100) {
          return toast(usePages ? `Enter a page between 0 and ${entry.page_count}` : "Enter a percentage between 0 and 100", "error");
        }
        setSaving(true);
        try {
          const updated = await api<LibraryEntry>(`/library/${entry.book.id}/progress`, { method: "POST", body });
          onSaved(updated);
          toast(updated.status === "completed" ? `Finished “${entry.book.title}”` : "Progress saved");
        } catch (err) {
          toast(errorMessage(err), "error");
        } finally {
          setSaving(false);
        }
      }}
    >
      {usePages ? (
        <Field label={`Page (of ${entry.page_count})`} type="number" min={0} max={entry.page_count!} value={page} onChange={(e) => setPage(e.target.value)} className="w-36" />
      ) : (
        <Field label="Percent read" type="number" min={0} max={100} value={pct} onChange={(e) => setPct(e.target.value)} className="w-32" />
      )}
      <Button type="submit" size="md" variant="secondary" loading={saving}>
        Save progress
      </Button>
    </form>
  );
}

export default function ReadingPage() {
  const toast = useToast();
  const reading = useApi<Paged<LibraryEntry>>("/library", { status: "reading", size: 50 });
  const stats = useApi<UserStats>("/users/me/stats");
  const [goalOpen, setGoalOpen] = useState(false);
  const [target, setTarget] = useState("");
  const year = new Date().getFullYear();
  const goal = stats.data?.yearly_goal;

  return (
    <div className="space-y-12">
      <PageHeader title="Reading tracker" description="Log pages as you go. Finishing a book updates your goal automatically." actions={<Button variant="secondary" onClick={() => { setTarget(goal?.target?.toString() ?? ""); setGoalOpen(true); }}><Target className="h-4 w-4" aria-hidden /> {goal?.target ? "Change goal" : "Set a yearly goal"}</Button>} />

      <section className="grid gap-8 lg:grid-cols-[1fr_1.2fr]">
        <div>
          <h2 className="text-xl">{year} goal</h2>
          {stats.loading ? (
            <Skeleton className="mt-4 h-24 w-full" />
          ) : goal?.target ? (
            <div className="mt-4">
              <p className="font-serif text-5xl text-ink tabular-nums">
                {goal.completed}
                <span className="text-2xl text-charcoal-400"> of {goal.target} books</span>
              </p>
              <div className="mt-4 h-2 rounded-full bg-paper-200" role="progressbar" aria-valuenow={goal.percent ?? 0} aria-valuemin={0} aria-valuemax={100} aria-label="Yearly goal progress">
                <div className="h-2 rounded-full bg-cloth" style={{ width: `${Math.min(100, goal.percent ?? 0)}%` }} />
              </div>
              <p className="mt-2 text-sm text-charcoal-400">{goal.completed >= goal.target ? "Goal reached." : `${goal.target - goal.completed} to go.`}</p>
            </div>
          ) : (
            <p className="mt-3 text-charcoal-400">No goal for {year} yet. A goal makes the monthly chart more useful.</p>
          )}
        </div>
        <div>
          <h2 className="text-xl">Finished per month</h2>
          {stats.data ? <MonthlyGoalChart data={stats.data.monthly_completed} /> : <Skeleton className="mt-4 h-[220px] w-full" />}
        </div>
      </section>

      <section>
        <h2 className="text-xl">Pages logged</h2>
        <p className="mb-3 text-sm text-charcoal-400">Pages per day from your progress updates, last 90 days</p>
        {stats.data ? stats.data.pages_per_day.some((d) => d.value > 0) ? <DailyBars data={stats.data.pages_per_day} name="Pages" /> : <p className="text-sm text-charcoal-400">Log progress on a book to start this chart.</p> : <Skeleton className="h-[200px] w-full" />}
      </section>

      <section>
        <h2 className="mb-2 text-xl">In progress</h2>
        {reading.error ? (
          <ErrorState error={reading.error} onRetry={reading.reload} />
        ) : reading.loading ? (
          <SkeletonList rows={3} />
        ) : !reading.data?.items.length ? (
          <EmptyState title="No books in progress" body="Open a book and mark it as Reading to track it here." action={<ButtonLink href="/library" variant="secondary">Pick from your list</ButtonLink>} />
        ) : (
          <div className="divide-y divide-paper-200">
            {reading.data.items.map((e) => (
              <BookRow key={e.id} book={e.book} right={<span className="font-serif text-2xl tabular-nums text-ink">{Math.round(e.progress_percent ?? 0)}%</span>}>
                <ProgressForm
                  entry={e}
                  onSaved={(u) => {
                    reading.setData({ ...reading.data!, items: u.status === "reading" ? reading.data!.items.map((x) => (x.id === u.id ? u : x)) : reading.data!.items.filter((x) => x.id !== u.id) });
                    void stats.reload();
                  }}
                />
              </BookRow>
            ))}
          </div>
        )}
      </section>

      <Modal
        open={goalOpen}
        onClose={() => setGoalOpen(false)}
        title={`Books to read in ${year}`}
        footer={
          <>
            <Button variant="secondary" onClick={() => setGoalOpen(false)}>
              Cancel
            </Button>
            <Button
              onClick={async () => {
                const n = Number(target);
                if (!Number.isInteger(n) || n < 1 || n > 1000) return toast("Enter a whole number between 1 and 1000", "error");
                try {
                  await api("/reading/goals", { method: "PUT", body: { year, target_books: n } });
                  toast("Goal saved");
                  setGoalOpen(false);
                  void stats.reload();
                } catch (e) {
                  toast(errorMessage(e), "error");
                }
              }}
            >
              Save goal
            </Button>
          </>
        }
      >
        <Field label="Number of books" type="number" min={1} max={1000} value={target} onChange={(e) => setTarget(e.target.value)} />
      </Modal>
    </div>
  );
}
