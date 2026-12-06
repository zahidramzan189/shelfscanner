"use client";

import { use, useState } from "react";
import { useRouter } from "next/navigation";
import { Plus, X } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { BookTile } from "@/components/books/BookCover";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { EmptyState, ErrorState, PageHeader, SkeletonShelf } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { BookPicker } from "@/features/books/BookPicker";
import type { BookCard } from "@/types";

interface Collection { id: string; name: string; description: string | null; books: BookCard[] }

export default function CollectionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const toast = useToast();
  const { data, error, loading, reload, setData } = useApi<Collection>(`/collections/${id}`);
  const [picker, setPicker] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  if (error) return <ErrorState error={error} onRetry={reload} />;
  return (
    <>
      <PageHeader
        title={data?.name ?? "Collection"}
        description={data?.description ?? undefined}
        actions={
          <>
            <Button onClick={() => setPicker(true)}>
              <Plus className="h-4 w-4" aria-hidden /> Add a book
            </Button>
            <Button variant="ghost" onClick={() => setConfirmDelete(true)}>
              Delete collection
            </Button>
          </>
        }
      />
      {loading || !data ? (
        <SkeletonShelf />
      ) : !data.books.length ? (
        <EmptyState title="This collection is empty" body="Add books from the catalog, or from any book's page." action={<Button onClick={() => setPicker(true)}>Add a book</Button>} />
      ) : (
        <div className="grid grid-cols-2 gap-x-5 gap-y-8 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {data.books.map((b) => (
            <div key={b.id} className="relative">
              <BookTile book={b} />
              <button
                aria-label={`Remove ${b.title} from collection`}
                className="absolute right-1.5 top-1.5 rounded-full bg-white/90 p-1 text-charcoal shadow hover:text-danger"
                onClick={async () => {
                  try {
                    await api(`/collections/${id}/books/${b.id}`, { method: "DELETE" });
                    setData({ ...data, books: data.books.filter((x) => x.id !== b.id) });
                  } catch (e) {
                    toast(errorMessage(e), "error");
                  }
                }}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      )}
      <BookPicker
        open={picker}
        title="Add a book to this collection"
        onClose={() => setPicker(false)}
        onPick={async (b) => {
          setPicker(false);
          try {
            setData(await api<Collection>(`/collections/${id}/books`, { method: "POST", body: { book_id: b.id } }));
            toast(`Added “${b.title}”`);
          } catch (e) {
            toast(errorMessage(e), "error");
          }
        }}
      />
      <Modal
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Delete this collection?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirmDelete(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={async () => {
                await api(`/collections/${id}`, { method: "DELETE" });
                toast("Collection deleted");
                router.push("/collections");
              }}
            >
              Delete collection
            </Button>
          </>
        }
      >
        <p>The books stay in your library; only the grouping is removed.</p>
      </Modal>
    </>
  );
}
