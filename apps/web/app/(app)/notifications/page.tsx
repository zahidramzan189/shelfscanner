"use client";

import Link from "next/link";
import { useState } from "react";
import { Bell, Trash2 } from "lucide-react";
import clsx from "clsx";
import { api, errorMessage } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { Button, ButtonLink } from "@/components/ui/Button";
import { EmptyState, ErrorState, PageHeader, Pagination, SkeletonList } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { relativeTime } from "@/lib/format";
import type { Notification, Paged } from "@/types";

export default function NotificationsPage() {
  const toast = useToast();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [page, setPage] = useState(1);
  const { data, error, loading, reload, setData } = useApi<Paged<Notification> & { unread: number }>("/notifications", { unread_only: unreadOnly, page, size: 20 });

  async function markRead(n: Notification) {
    if (n.read || !data) return;
    setData({ ...data, unread: data.unread - 1, items: data.items.map((x) => (x.id === n.id ? { ...x, read: true } : x)) });
    await api(`/notifications/${n.id}/read`, { method: "PATCH" }).catch(() => {});
  }

  return (
    <>
      <PageHeader
        title="Notifications"
        description={data ? (data.unread ? `${data.unread} unread` : "You're all caught up.") : undefined}
        actions={
          <>
            <ButtonLink href="/settings#notifications" variant="ghost">
              Preferences
            </ButtonLink>
            <Button
              variant="secondary"
              disabled={!data?.unread}
              onClick={async () => {
                try {
                  await api("/notifications/read-all", { method: "POST" });
                  void reload();
                } catch (e) {
                  toast(errorMessage(e), "error");
                }
              }}
            >
              Mark all as read
            </Button>
          </>
        }
      />
      <label className="mb-4 flex items-center gap-2 text-sm">
        <input type="checkbox" className="h-4 w-4 accent-cloth" checked={unreadOnly} onChange={(e) => { setUnreadOnly(e.target.checked); setPage(1); }} /> Show unread only
      </label>
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading && !data ? (
        <SkeletonList rows={4} />
      ) : !data?.items.length ? (
        <EmptyState icon={<Bell className="h-6 w-6" />} title="No notifications" body="Account, security and reading updates appear here." />
      ) : (
        <>
          <ul className="divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white">
            {data.items.map((n) => (
              <li key={n.id} className={clsx("flex gap-3 p-4", !n.read && "bg-cloth-100/40")}>
                <span className={clsx("mt-2 h-2 w-2 shrink-0 rounded-full", n.read ? "bg-transparent" : "bg-cloth")} aria-label={n.read ? undefined : "Unread"} />
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-ink">{n.title}</p>
                  <p className="text-sm text-charcoal">{n.body}</p>
                  <div className="mt-1.5 flex gap-4 text-xs text-charcoal-400">
                    <span>{relativeTime(n.created_at)}</span>
                    {n.link && (
                      <Link href={n.link} onClick={() => markRead(n)} className="link">
                        Open
                      </Link>
                    )}
                    {!n.read && (
                      <button onClick={() => markRead(n)} className="hover:text-ink">
                        Mark as read
                      </button>
                    )}
                  </div>
                </div>
                <button
                  aria-label={`Delete notification ${n.title}`}
                  className="self-start p-1 text-charcoal-400 hover:text-danger"
                  onClick={async () => {
                    await api(`/notifications/${n.id}`, { method: "DELETE" }).catch((e) => toast(errorMessage(e), "error"));
                    void reload();
                  }}
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </li>
            ))}
          </ul>
          <Pagination page={page} size={20} total={data.total} onPage={setPage} />
        </>
      )}
    </>
  );
}
