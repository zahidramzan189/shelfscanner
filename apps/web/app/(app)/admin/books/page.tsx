"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { ImageUp, Plus } from "lucide-react";
import { api, ApiError, errorMessage } from "@/lib/api";
import { useApi, useDebounced } from "@/hooks/useApi";
import { BookCover } from "@/components/books/BookCover";
import { Button } from "@/components/ui/Button";
import { Field, TextArea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { ErrorState, PageHeader, Pagination, SkeletonList } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { authorsOf } from "@/lib/format";
import type { BookCard, BookDetail, Paged } from "@/types";

interface Form { title: string; subtitle: string; authors: string; genres: string; description: string; language: string; page_count: string; publication_year: string; publisher: string; isbn_13: string; isbn_10: string }
const EMPTY: Form = { title: "", subtitle: "", authors: "", genres: "", description: "", language: "en", page_count: "", publication_year: "", publisher: "", isbn_13: "", isbn_10: "" };

const toBody = (f: Form) => ({
  title: f.title.trim(),
  subtitle: f.subtitle.trim() || null,
  authors: f.authors.split(",").map((s) => s.trim()).filter(Boolean),
  genres: f.genres.split(",").map((s) => s.trim()).filter(Boolean),
  description: f.description.trim() || null,
  language: f.language.trim() || "en",
  page_count: f.page_count ? Number(f.page_count) : null,
  publication_year: f.publication_year ? Number(f.publication_year) : null,
  publisher: f.publisher.trim() || null,
  isbn_13: f.isbn_13.trim() || null,
  isbn_10: f.isbn_10.trim() || null,
});

export default function AdminBooks() {
  const toast = useToast();
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const dq = useDebounced(q);
  const { data, error, loading, reload } = useApi<Paged<BookCard>>("/books", { q: dq, page, size: 20, sort: dq ? "relevance" : "newest" });
  const [editing, setEditing] = useState<{ id: string | null; form: Form } | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [isbn, setIsbn] = useState("");
  const [importing, setImporting] = useState(false);
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const coverInput = useRef<HTMLInputElement>(null);
  const coverFor = useRef<string | null>(null);

  async function openEdit(id: string) {
    const b = await api<BookDetail>(`/books/${id}`);
    setErrors({});
    setEditing({
      id,
      form: { title: b.title, subtitle: b.subtitle ?? "", authors: b.authors.map((a) => a.name).join(", "), genres: b.genres.join(", "), description: b.description ?? "", language: b.language, page_count: b.page_count?.toString() ?? "", publication_year: b.publication_year?.toString() ?? "", publisher: b.publisher ?? "", isbn_13: b.isbn_13 ?? "", isbn_10: b.isbn_10 ?? "" },
    });
  }

  async function save() {
    if (!editing) return;
    const body = toBody(editing.form);
    const errs: Record<string, string> = {};
    if (!body.title) errs.title = "Title is required.";
    if (!body.authors.length) errs.authors = "At least one author is required.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setSaving(true);
    try {
      await api(editing.id ? `/books/${editing.id}` : "/books", { method: editing.id ? "PATCH" : "POST", body });
      toast(editing.id ? "Book updated" : "Book added");
      setEditing(null);
      void reload();
    } catch (e) {
      if (e instanceof ApiError && e.code === "invalid_isbn") setErrors({ isbn_13: e.message });
      else if (e instanceof ApiError && Object.keys(e.fieldErrors()).length) setErrors(e.fieldErrors());
      else toast(errorMessage(e), "error");
    } finally {
      setSaving(false);
    }
  }

  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => editing && setEditing({ ...editing, form: { ...editing.form, [k]: e.target.value } });

  return (
    <>
      <PageHeader title="Books" description="Create, edit and remove catalog entries. Uploading a cover also indexes it for recognition." actions={<Button onClick={() => { setErrors({}); setEditing({ id: null, form: EMPTY }); }}><Plus className="h-4 w-4" aria-hidden /> Add book</Button>} />
      <form
        className="mb-8 flex flex-wrap items-end gap-2 rounded-xl border border-paper-200 bg-white p-4"
        onSubmit={async (e) => {
          e.preventDefault();
          setImporting(true);
          try {
            const b = await api<BookDetail>("/books/import-isbn", { method: "POST", body: { isbn } });
            toast(`Imported “${b.title}”`);
            setIsbn("");
            void reload();
          } catch (err) {
            toast(errorMessage(err), "error");
          } finally {
            setImporting(false);
          }
        }}
      >
        <Field label="Import by ISBN (Open Library / Google Books)" value={isbn} onChange={(e) => setIsbn(e.target.value)} placeholder="978…" className="w-72" />
        <Button type="submit" variant="secondary" loading={importing} disabled={isbn.replace(/[^0-9Xx]/g, "").length < 10}>
          Import
        </Button>
      </form>
      <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Search the catalog" className="field-input mb-4 max-w-sm" aria-label="Search books" />
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading && !data ? (
        <SkeletonList />
      ) : (
        <ul className="divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white">
          {data?.items.map((b) => (
            <li key={b.id} className="flex items-center gap-4 p-3">
              <BookCover book={b} className="w-10 shrink-0" />
              <div className="min-w-0 flex-1">
                <Link href={`/books/${b.id}`} className="truncate font-serif text-ink hover:underline">
                  {b.title}
                </Link>
                <p className="truncate text-xs text-charcoal-400">
                  {authorsOf(b)}
                  {b.isbn_13 ? `, ISBN ${b.isbn_13}` : ""}
                </p>
              </div>
              <Button size="sm" variant="ghost" aria-label={`Upload cover for ${b.title}`} onClick={() => { coverFor.current = b.id; coverInput.current?.click(); }}>
                <ImageUp className="h-4 w-4" />
              </Button>
              <Button size="sm" variant="secondary" onClick={() => openEdit(b.id)}>
                Edit
              </Button>
              <Button size="sm" variant="ghost" className="text-danger" onClick={() => setDeleteId(b.id)}>
                Delete
              </Button>
            </li>
          ))}
        </ul>
      )}
      {data && <Pagination page={page} size={20} total={data.total} onPage={setPage} />}
      <input
        ref={coverInput}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        className="sr-only"
        aria-label="Upload cover image"
        onChange={async (e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f || !coverFor.current) return;
          const fd = new FormData();
          fd.append("file", f);
          try {
            await api(`/books/${coverFor.current}/cover`, { method: "POST", body: fd });
            toast("Cover uploaded and indexed for recognition");
            void reload();
          } catch (err) {
            toast(errorMessage(err), "error");
          }
        }}
      />
      <Modal open={!!editing} onClose={() => setEditing(null)} title={editing?.id ? "Edit book" : "Add book"} footer={<><Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button><Button loading={saving} onClick={save}>{editing?.id ? "Save changes" : "Add book"}</Button></>}>
        {editing && (
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Title" value={editing.form.title} onChange={set("title")} error={errors.title} className="sm:col-span-2" />
            <Field label="Subtitle" value={editing.form.subtitle} onChange={set("subtitle")} className="sm:col-span-2" />
            <Field label="Authors (comma separated)" value={editing.form.authors} onChange={set("authors")} error={errors.authors} className="sm:col-span-2" />
            <Field label="Genres (comma separated)" value={editing.form.genres} onChange={set("genres")} className="sm:col-span-2" />
            <Field label="ISBN-13" value={editing.form.isbn_13} onChange={set("isbn_13")} error={errors.isbn_13} />
            <Field label="ISBN-10" value={editing.form.isbn_10} onChange={set("isbn_10")} error={errors.isbn_10} />
            <Field label="Publisher" value={editing.form.publisher} onChange={set("publisher")} />
            <Field label="Year" type="number" value={editing.form.publication_year} onChange={set("publication_year")} error={errors.publication_year} />
            <Field label="Pages" type="number" value={editing.form.page_count} onChange={set("page_count")} error={errors.page_count} />
            <Field label="Language code" value={editing.form.language} onChange={set("language")} maxLength={12} />
            <TextArea label="Description" value={editing.form.description} onChange={set("description")} className="sm:col-span-2" />
          </div>
        )}
      </Modal>
      <Modal
        open={!!deleteId}
        onClose={() => setDeleteId(null)}
        title="Delete this book?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setDeleteId(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={async () => {
                try {
                  await api(`/books/${deleteId}`, { method: "DELETE" });
                  toast("Book deleted");
                  setDeleteId(null);
                  void reload();
                } catch (e) {
                  toast(errorMessage(e), "error");
                }
              }}
            >
              Delete book
            </Button>
          </>
        }
      >
        <p>It disappears from the catalog and from recognition. Readers&apos; history is kept.</p>
      </Modal>
    </>
  );
}
