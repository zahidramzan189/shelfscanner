"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import { useAuth } from "@/lib/auth";

const TABS = [
  ["/admin", "Overview"],
  ["/admin/users", "Users"],
  ["/admin/books", "Books"],
  ["/admin/scans", "Scans"],
  ["/admin/models", "AI models"],
  ["/admin/system", "System"],
  ["/admin/reports", "Moderation"],
  ["/admin/audit", "Audit log"],
  ["/admin/settings", "Platform settings"],
];

/** Navigation only. Every admin API route re-checks permissions on the server. */
export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const { can } = useAuth();
  const pathname = usePathname();
  if (!can("admin:access"))
    return (
      <div className="max-w-md">
        <h1 className="text-2xl">You don&apos;t have access to the admin console</h1>
        <p className="mt-2 text-charcoal-400">Ask an administrator if you need moderator or admin access.</p>
      </div>
    );
  return (
    <div>
      <nav className="-mx-1 mb-8 flex gap-1 overflow-x-auto border-b border-paper-200 pb-px" aria-label="Admin">
        {TABS.map(([href, label]) => {
          const active = href === "/admin" ? pathname === href : pathname.startsWith(href);
          return (
            <Link key={href} href={href} aria-current={active ? "page" : undefined} className={clsx("whitespace-nowrap border-b-2 px-3 py-2.5 text-sm", active ? "border-cloth font-medium text-ink" : "border-transparent text-charcoal-400 hover:text-ink")}>
              {label}
            </Link>
          );
        })}
      </nav>
      {children}
    </div>
  );
}
