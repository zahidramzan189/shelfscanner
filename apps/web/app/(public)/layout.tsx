"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Menu, X } from "lucide-react";
import clsx from "clsx";
import { Logo } from "@/components/layout/Logo";
import { ButtonLink } from "@/components/ui/Button";
import { useAuth } from "@/lib/auth";

const NAV = [
  { href: "/features", label: "Features" },
  { href: "/how-it-works", label: "How it works" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
];

export default function PublicLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  return (
    <div className="flex min-h-screen flex-col">
      <header className={clsx("sticky top-0 z-40 backdrop-blur-xl transition-colors", pathname === "/" ? "dark-surface border-b border-white/10 bg-ink-900/85 text-white" : "border-b border-paper-200 bg-paper/85")}>
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5">
          <Logo dark={pathname === "/"} />
          <nav className="hidden items-center gap-7 text-[15px] md:flex" aria-label="Main">
            {NAV.map((n) => (
              <Link key={n.href} href={n.href} className={clsx(pathname === "/" ? "text-ink-300 hover:text-white" : "hover:text-ink", pathname === n.href ? "font-medium text-ink" : pathname !== "/" && "text-charcoal-400")}>
                {n.label}
              </Link>
            ))}
          </nav>
          <div className="hidden items-center gap-2 md:flex">
            {user ? (
              <ButtonLink href="/dashboard">Open your library</ButtonLink>
            ) : (
              <>
                <ButtonLink href="/login" variant="ghost" className={pathname === "/" ? "text-white hover:bg-white/10" : ""}>
                  Sign in
                </ButtonLink>
                <ButtonLink href="/register" className="shine">Create account</ButtonLink>
              </>
            )}
          </div>
          <button className="rounded-md p-2 md:hidden" onClick={() => setOpen(!open)} aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open}>
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
        {open && (
          <nav className="border-t border-paper-200 bg-paper px-5 py-4 md:hidden" aria-label="Mobile">
            <div className="flex flex-col gap-3">
              {NAV.map((n) => (
                <Link key={n.href} href={n.href} onClick={() => setOpen(false)} className="py-1 text-ink">
                  {n.label}
                </Link>
              ))}
              <div className="mt-2 flex gap-2">
                {user ? (
                  <ButtonLink href="/dashboard" className="flex-1">
                    Open your library
                  </ButtonLink>
                ) : (
                  <>
                    <ButtonLink href="/login" variant="secondary" className="flex-1">
                      Sign in
                    </ButtonLink>
                    <ButtonLink href="/register" className="flex-1">
                      Create account
                    </ButtonLink>
                  </>
                )}
              </div>
            </div>
          </nav>
        )}
      </header>
      <main id="main" className="flex-1">
        {children}
      </main>
      <footer className="border-t border-paper-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-5 py-8 text-sm text-charcoal-400 sm:flex-row sm:items-center sm:justify-between">
          <Logo />
          <div className="flex flex-wrap gap-5">
            {NAV.map((n) => (
              <Link key={n.href} href={n.href} className="hover:text-ink">
                {n.label}
              </Link>
            ))}
            <Link href="/terms" className="hover:text-ink">
              Terms and privacy
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
