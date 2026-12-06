"use client";

import { Heart } from "lucide-react";
import { useApi } from "@/hooks/useApi";
import { BookTile } from "@/components/books/BookCover";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, ErrorState, PageHeader, SkeletonShelf } from "@/components/ui/States";
import type { BookCard, Paged } from "@/types";

export default function FavoritesPage() {
  const { data, error, loading, reload } = useApi<Paged<BookCard>>("/favorites", { size: 100 });
  return (
    <>
      <PageHeader title="Favorites" description="The books you'd hand to a friend." />
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading ? (
        <SkeletonShelf />
      ) : !data?.items.length ? (
        <EmptyState icon={<Heart className="h-6 w-6" />} title="No favorites yet" body="Tap the heart on any book page to keep it here." action={<ButtonLink href="/library" variant="secondary">Open library</ButtonLink>} />
      ) : (
        <div className="grid grid-cols-2 gap-x-5 gap-y-8 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {data.items.map((b) => (
            <BookTile key={b.id} book={b} />
          ))}
        </div>
      )}
    </>
  );
}
