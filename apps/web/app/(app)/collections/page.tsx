"use client";

import Link from "next/link";
import { useState } from "react";
import { FolderHeart, Plus } from "lucide-react";
import { api, ApiError, errorMessage } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { BookCover } from "@/components/books/BookCover";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import type { BookCard } from "@/types";

interface Collection { id: string; name: string; description: string | null; book_count: number; preview: BookCard[] }

export default function CollectionsPage() {
  const toast = useToast();
  const { data, error, loading, reload } = useApi<Collection[]>("/collections");
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [err, setErr] = useState<string>();
  const [saving, setSaving] = useState(false);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return setErr("Give the collection a name.");
    setSaving(true);
    try {
      await api("/collections", { method: "POST", body: { name: name.trim(), description: description.trim() || null } });
      toast(`Created “${name.trim()}”`);
      setOpen(false);
      setName("");
      setDescription("");
      void reload();
    } catch (e2) {
      setErr(e2 instanceof ApiError ? e2.message : errorMessage(e2));
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeader title="Collections" description="Group books your own way. Collections are private to you." actions={<Button onClick={() => { setErr(undefined); setOpen(true); }}><Plus className="h-4 w-4" aria-hidden /> New collection</Button>} />
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-44" />)}</div>
      ) : !data?.length ? (
        <EmptyState icon={<FolderHeart className="h-6 w-6" />} title="No collections yet" body="Try “Summer reading”, “Gifts to buy” or “Books that changed my mind”." action={<Button onClick={() => setOpen(true)}>Create a collection</Button>} />
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {data.map((c) => (
            <Link key={c.id} href={`/collections/${c.id}`} className="panel group p-5 hover:border-paper-300">
              <div className="flex h-24 items-end gap-2">
                {c.preview.length ? c.preview.map((b) => <BookCover key={b.id} book={b} className="w-14" />) : <span className="text-sm text-charcoal-400">Empty</span>}
              </div>
              <p className="mt-4 font-serif text-lg text-ink group-hover:underline">{c.name}</p>
              <p className="text-sm text-charcoal-400">{c.book_count} {c.book_count === 1 ? "book" : "books"}</p>
            </Link>
          ))}
        </div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="New collection">
        <form onSubmit={create} className="space-y-4">
          <Field label="Name" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} error={err} />
          <Field label="Description (optional)" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={500} />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Create collection
            </Button>
          </div>
        </form>
      </Modal>
    </>
  );
}
