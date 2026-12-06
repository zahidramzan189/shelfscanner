"use client";

import { useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi, useDebounced } from "@/hooks/useApi";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Field";
import { Badge, ErrorState, PageHeader, Pagination, SkeletonList } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { relativeTime } from "@/lib/format";
import type { Paged, User } from "@/types";

type AdminUser = User & { is_active: boolean; last_login_at: string | null; scan_count: number };

export default function AdminUsers() {
  const { user: me, can } = useAuth();
  const toast = useToast();
  const [q, setQ] = useState("");
  const [role, setRole] = useState("");
  const [page, setPage] = useState(1);
  const dq = useDebounced(q);
  const { data, error, loading, reload, setData } = useApi<Paged<AdminUser>>("/admin/users", { q: dq, role, page, size: 25 });
  const editable = can("users:write");

  async function update(u: AdminUser, body: { is_active?: boolean; roles?: string[] }) {
    try {
      const updated = await api<AdminUser>(`/admin/users/${u.id}`, { method: "PATCH", body });
      setData(data && { ...data, items: data.items.map((x) => (x.id === u.id ? { ...x, ...updated } : x)) });
      toast("User updated");
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  }

  return (
    <>
      <PageHeader title="Users" description={data ? `${data.total} accounts` : undefined} />
      <div className="mb-5 flex flex-col gap-3 sm:flex-row">
        <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Search email or username" className="field-input sm:max-w-xs" aria-label="Search users" />
        <Select value={role} onChange={(e) => { setRole(e.target.value); setPage(1); }} aria-label="Filter by role" className="sm:w-44">
          <option value="">All roles</option>
          <option value="admin">Admins</option>
          <option value="moderator">Moderators</option>
          <option value="user">Users</option>
        </Select>
      </div>
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading && !data ? (
        <SkeletonList />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-paper-200 bg-white">
          <table className="w-full min-w-[760px] text-sm">
            <thead className="border-b border-paper-200 text-left text-xs text-charcoal-400">
              <tr>
                <th className="p-3 font-normal">User</th>
                <th className="p-3 font-normal">Role</th>
                <th className="p-3 font-normal">Scans</th>
                <th className="p-3 font-normal">Last sign-in</th>
                <th className="p-3 font-normal">Status</th>
                <th className="p-3" />
              </tr>
            </thead>
            <tbody>
              {data?.items.map((u) => {
                const top = u.roles.includes("admin") ? "admin" : u.roles.includes("moderator") ? "moderator" : "user";
                return (
                  <tr key={u.id} className="border-b border-paper-200 last:border-0">
                    <td className="p-3">
                      <p className="font-medium text-ink">{u.full_name}</p>
                      <p className="text-xs text-charcoal-400">
                        @{u.username}, {u.email} {!u.email_verified && <Badge tone="warn">unverified</Badge>}
                      </p>
                    </td>
                    <td className="p-3">
                      <select
                        className="field-input h-9 w-36 py-0"
                        value={top}
                        disabled={!editable || u.id === me?.id}
                        aria-label={`Role for ${u.username}`}
                        onChange={(e) => update(u, { roles: e.target.value === "user" ? ["user"] : ["user", e.target.value] })}
                      >
                        <option value="user">User</option>
                        <option value="moderator">Moderator</option>
                        <option value="admin">Admin</option>
                      </select>
                    </td>
                    <td className="p-3 tabular-nums">{u.scan_count}</td>
                    <td className="p-3 text-charcoal-400">{u.last_login_at ? relativeTime(u.last_login_at) : "Never"}</td>
                    <td className="p-3">{u.is_active ? <Badge tone="good">Active</Badge> : <Badge tone="bad">Deactivated</Badge>}</td>
                    <td className="p-3 text-right">
                      {editable && u.id !== me?.id && (
                        <Button size="sm" variant={u.is_active ? "ghost" : "secondary"} onClick={() => update(u, { is_active: !u.is_active })}>
                          {u.is_active ? "Deactivate" : "Reactivate"}
                        </Button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} size={25} total={data.total} onPage={setPage} />}
    </>
  );
}
