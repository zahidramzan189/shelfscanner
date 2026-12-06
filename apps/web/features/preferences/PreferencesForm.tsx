"use client";

import { useEffect, useState } from "react";
import { X } from "lucide-react";
import clsx from "clsx";
import { useApi } from "@/hooks/useApi";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/States";
import type { Preferences } from "@/types";

const LANGUAGES = [["en", "English"], ["es", "Spanish"], ["fr", "French"], ["de", "German"], ["ur", "Urdu"], ["ar", "Arabic"]];
const INTERESTS = ["Big ideas", "Page-turners", "Beautiful prose", "Learning something", "Comfort reads", "Short books", "Classics I missed"];

function Chips({ value, options, onChange, label }: { value: string[]; options: string[]; onChange: (v: string[]) => void; label: string }) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium text-ink">{label}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => {
          const on = value.includes(o);
          return (
            <button key={o} type="button" aria-pressed={on} onClick={() => onChange(on ? value.filter((x) => x !== o) : [...value, o])} className={clsx("rounded-full border px-3.5 py-1.5 text-sm transition-colors", on ? "border-cloth bg-cloth text-white" : "border-paper-300 bg-white hover:border-charcoal-400")}>
              {o}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

export function PreferencesForm({ initial, submitLabel, onSubmit, saving }: { initial: Preferences; submitLabel: string; onSubmit: (p: Preferences) => void; saving: boolean }) {
  const genres = useApi<{ name: string }[]>("/genres");
  const [p, setP] = useState<Preferences>(initial);
  const [author, setAuthor] = useState("");
  useEffect(() => setP(initial), [initial]);

  const addAuthor = () => {
    const a = author.trim();
    if (a && !p.favorite_authors.includes(a) && p.favorite_authors.length < 20) setP({ ...p, favorite_authors: [...p.favorite_authors, a] });
    setAuthor("");
  };

  return (
    <form
      className="space-y-8"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(p);
      }}
    >
      {genres.loading ? <Skeleton className="h-20 w-full" /> : <Chips label="Genres you enjoy" options={(genres.data ?? []).map((g) => g.name)} value={p.favorite_genres} onChange={(v) => setP({ ...p, favorite_genres: v })} />}
      <Chips label="What you look for in a book" options={INTERESTS} value={p.reading_interests} onChange={(v) => setP({ ...p, reading_interests: v })} />
      <div>
        <label htmlFor="author-input" className="mb-2 block text-sm font-medium text-ink">
          Favourite authors
        </label>
        <div className="flex gap-2">
          <input
            id="author-input"
            value={author}
            onChange={(e) => setAuthor(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addAuthor();
              }
            }}
            className="field-input"
            placeholder="Type a name and press Enter"
            maxLength={80}
          />
          <Button variant="secondary" onClick={addAuthor}>
            Add
          </Button>
        </div>
        <div className="mt-2 flex flex-wrap gap-2">
          {p.favorite_authors.map((a) => (
            <span key={a} className="inline-flex items-center gap-1 rounded-full bg-paper-200 px-3 py-1 text-sm">
              {a}
              <button type="button" aria-label={`Remove ${a}`} onClick={() => setP({ ...p, favorite_authors: p.favorite_authors.filter((x) => x !== a) })}>
                <X className="h-3.5 w-3.5" />
              </button>
            </span>
          ))}
        </div>
      </div>
      <Chips label="Languages you read" options={LANGUAGES.map((l) => l[1])} value={p.preferred_languages.map((c) => LANGUAGES.find((l) => l[0] === c)?.[1] ?? c)} onChange={(v) => setP({ ...p, preferred_languages: v.map((n) => LANGUAGES.find((l) => l[1] === n)?.[0] ?? n) })} />
      <div>
        <label htmlFor="goal" className="mb-2 block text-sm font-medium text-ink">
          Books you&apos;d like to read this year
        </label>
        <input id="goal" type="number" min={1} max={1000} value={p.yearly_goal ?? ""} onChange={(e) => setP({ ...p, yearly_goal: e.target.value ? Math.max(1, Math.min(1000, Number(e.target.value))) : null })} className="field-input w-32" placeholder="Optional" />
      </div>
      <Button type="submit" size="lg" loading={saving}>
        {submitLabel}
      </Button>
    </form>
  );
}
