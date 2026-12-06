"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import clsx from "clsx";
import {
  Bell, BookMarked, Bot, Camera, Compass, FolderHeart, Heart, History, Home, LineChart, LogOut, Menu, Search,
  Settings, Shield, Sparkles, User as UserIcon, X,
} from "lucide-react";
import { Logo } from "./Logo";
import { Aurora } from "@/components/fx/Effects";
import { useAuth } from "@/lib/auth";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";

const GROUPS = [
  { label: null, items: [{ href: "/dashboard", label: "Home", icon: Home }, { href: "/scan", label: "Scan a book", icon: Camera }, { href: "/history", label: "Scan history", icon: History }] },
  { label: "Your books", items: [{ href: "/library", label: "Library", icon: BookMarked }, { href: "/reading", label: "Reading tracker", icon: LineChart }, { href: "/collections", label: "Collections", icon: FolderHeart }, { href: "/favorites", label: "Favorites", icon: Heart }] },
  { label: "Discover", items: [{ href: "/discover", label: "Browse catalog", icon: Compass }, { href: "/recommendations", label: "For you", icon: Sparkles }, { href: "/search", label: "Search", icon: Search }, { href: "/assistant", label: "Assistant", icon: Bot }] },
];

function NavLink({ href, label, icon: Icon, onClick }: { href: string; label: string; icon: React.ElementType; onClick?: () => void }) {
  const pathname = usePathname();
  const active = pathname === href || (href !== "/dashboard" && pathname.startsWith(href + "/"));
  return (
    <Link
      href={href}
      onClick={onClick}
      aria-current={active ? "page" : undefined}
      className={clsx("relative flex items-center gap-3 rounded-lg px-3 py-2 text-[14.5px] transition-colors", active ? "text-white" : "text-ink-300 hover:bg-white/5 hover:text-white")}
    >
      {active && <motion.span layoutId="nav-active" className="absolute inset-0 rounded-lg border border-white/10 bg-white/10 shadow-[inset_0_1px_0_rgba(255,255,255,.08)]" transition={{ type: "spring", stiffness: 400, damping: 34 }} />}
      <Icon className={clsx("relative h-[18px] w-[18px]", active && href === "/scan" ? "text-brass" : "")} aria-hidden />
      <span className="relative">{label}</span>
    </Link>
  );
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { user, can, logout } = useAuth();
  return (
    <div className="dark-surface relative flex h-full flex-col overflow-hidden bg-ink-900 px-3 py-5">
      <Aurora intensity={0.35} />
      <div className="relative px-3">
        <Logo dark href="/dashboard" />
      </div>
      <nav className="relative mt-8 flex-1 space-y-6 overflow-y-auto" aria-label="App">
        {GROUPS.map((g, i) => (
          <div key={i}>
            {g.label && <p className="mb-1.5 px-3 text-xs text-ink-300/70">{g.label}</p>}
            <div className="space-y-0.5">
              {g.items.map((it) => (
                <NavLink key={it.href} {...it} onClick={onNavigate} />
              ))}
            </div>
          </div>
        ))}
        {can("admin:access") && (
          <div>
            <p className="mb-1.5 px-3 text-xs text-ink-300/70">Administration</p>
            <NavLink href="/admin" label="Admin console" icon={Shield} onClick={onNavigate} />
          </div>
        )}
      </nav>
      <div className="relative mt-4 border-t border-white/10 pt-4">
        <NavLink href="/profile" label={user?.full_name ?? "Profile"} icon={UserIcon} onClick={onNavigate} />
        <NavLink href="/settings" label="Settings" icon={Settings} onClick={onNavigate} />
        <button onClick={() => void logout()} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-[14.5px] text-ink-300 hover:bg-white/5 hover:text-white">
          <LogOut className="h-[18px] w-[18px]" aria-hidden /> Sign out
        </button>
      </div>
    </div>
  );
}

function useUnread() {
  const [unread, setUnread] = useState(0);
  const pathname = usePathname();
  useEffect(() => {
    let alive = true;
    const load = () => api<{ unread: number }>("/notifications/unread-count").then((r) => alive && setUnread(r.unread)).catch(() => {});
    load();
    const t = setInterval(load, 60_000);
    return () => {
      alive = false;
      clearInterval(t);
    };
  }, [pathname]);
  return unread;
}

function MaintenanceBanner() {
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => {
    api<{ maintenance_banner: string | null }>("/config/public").then((c) => setMsg(c.maintenance_banner)).catch(() => {});
  }, []);
  if (!msg) return null;
  return <div role="status" className="border-b border-ink-700 bg-ink px-5 py-2 text-sm text-white">{msg}</div>;
}

function VerifyBanner() {
  const { user } = useAuth();
  const toast = useToast();
  const [sending, setSending] = useState(false);
  if (!user || user.email_verified) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-brass/40 bg-brass-100 px-5 py-2.5 text-sm text-ink">
      <span>Verify your email to unlock scanning and the assistant. We sent a link to {user.email}.</span>
      <Button
        size="sm"
        variant="secondary"
        loading={sending}
        onClick={async () => {
          setSending(true);
          try {
            await api("/auth/resend-verification", { method: "POST" });
            toast("Verification email sent");
          } catch (e) {
            toast((e as Error).message, "error");
          } finally {
            setSending(false);
          }
        }}
      >
        Resend link
      </Button>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [drawer, setDrawer] = useState(false);
  const [q, setQ] = useState("");
  const unread = useUnread();

  useEffect(() => {
    if (!loading && !user) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [loading, user, router, pathname]);
  useEffect(() => setDrawer(false), [pathname]);

  if (loading || !user)
    return (
      <div className="flex min-h-screen items-center justify-center" role="status" aria-label="Loading your account">
        <div className="h-10 w-10 animate-pulse rounded-lg bg-ink" />
      </div>
    );

  return (
    <div className="min-h-screen bg-[radial-gradient(1200px_600px_at_80%_-10%,rgba(31,111,92,.08),transparent),radial-gradient(900px_500px_at_0%_0%,rgba(43,61,102,.07),transparent)] lg:grid lg:grid-cols-[248px_1fr]">
      <aside className="sticky top-0 hidden h-screen lg:block">
        <SidebarContent />
      </aside>
      <AnimatePresence>
        {drawer && (
          <motion.div className="fixed inset-0 z-50 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="absolute inset-0 bg-ink-900/50" onClick={() => setDrawer(false)} aria-hidden />
            <motion.div className="absolute inset-y-0 left-0 w-[280px]" initial={{ x: -280 }} animate={{ x: 0 }} exit={{ x: -280 }} transition={{ type: "spring", damping: 30, stiffness: 300 }}>
              <SidebarContent onNavigate={() => setDrawer(false)} />
              <button onClick={() => setDrawer(false)} className="absolute right-3 top-4 rounded-md p-1.5 text-white" aria-label="Close menu">
                <X className="h-5 w-5" />
              </button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-paper-200/70 bg-paper/70 px-4 backdrop-blur-xl sm:px-6">
          <button className="rounded-md p-2 lg:hidden" onClick={() => setDrawer(true)} aria-label="Open menu">
            <Menu className="h-5 w-5" />
          </button>
          <form
            role="search"
            className="relative max-w-md flex-1"
            onSubmit={(e) => {
              e.preventDefault();
              if (q.trim()) router.push(`/search?q=${encodeURIComponent(q.trim())}`);
            }}
          >
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-400" aria-hidden />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search titles, authors, ISBNs" aria-label="Search books" className="field-input h-10 py-0 pl-9" />
          </form>
          <Link href="/notifications" className="relative ml-auto rounded-lg p-2 text-charcoal hover:bg-paper-200" aria-label={`Notifications${unread ? `, ${unread} unread` : ""}`}>
            <Bell className="h-5 w-5" />
            {unread > 0 && <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-danger px-1 text-[10px] font-semibold text-white">{unread > 9 ? "9+" : unread}</span>}
          </Link>
          <Link href="/profile" className="hidden h-9 w-9 items-center justify-center overflow-hidden rounded-full bg-cloth text-sm font-medium text-white sm:flex" aria-label="Your profile">
            {user.avatar_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={user.avatar_url} alt="" className="h-full w-full object-cover" />
            ) : (
              user.full_name.slice(0, 1).toUpperCase()
            )}
          </Link>
        </header>
        <MaintenanceBanner />
        <VerifyBanner />
        <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 pb-28 pt-8 sm:px-6 lg:pb-12">
          {children}
        </main>
      </div>
      {/* Mobile tab bar: scanning is the primary action, so it gets the centre slot. */}
      <nav className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-paper-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden" aria-label="Quick">
        {[
          { href: "/dashboard", label: "Home", icon: Home },
          { href: "/library", label: "Library", icon: BookMarked },
          { href: "/scan", label: "Scan", icon: Camera },
          { href: "/recommendations", label: "For you", icon: Sparkles },
          { href: "/search", label: "Search", icon: Search },
        ].map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(href + "/");
          return href === "/scan" ? (
            <Link key={href} href={href} className="-mt-5 flex flex-col items-center gap-1 text-[11px] text-ink">
              <span className="flex h-14 w-14 items-center justify-center rounded-full bg-ink text-brass shadow-panel">
                <Icon className="h-6 w-6" aria-hidden />
              </span>
              {label}
            </Link>
          ) : (
            <Link key={href} href={href} aria-current={active ? "page" : undefined} className={clsx("flex flex-col items-center gap-1 py-2.5 text-[11px]", active ? "text-cloth" : "text-charcoal-400")}>
              <Icon className="h-5 w-5" aria-hidden />
              {label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
