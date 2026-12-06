import type { ReadingStatus } from "@/types";

export const STATUS_LABEL: Record<ReadingStatus, string> = {
  want_to_read: "Want to read",
  reading: "Reading",
  completed: "Finished",
  abandoned: "Stopped",
};

export function authorsOf(b: { authors: { name: string }[] }): string {
  return b.authors.map((a) => a.name).join(", ");
}

export function relativeTime(iso: string): string {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`;
  if (diff < 86400 * 7) return `${Math.floor(diff / 86400)} d ago`;
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export function percent(x: number | null | undefined, digits = 0): string {
  return x == null ? "—" : `${(x * 100).toFixed(digits)}%`;
}

/** Mirrors the server policy in app/core/security.py:password_problems. */
export function passwordChecks(pw: string, username = "", email = "") {
  const classes = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(pw)).length;
  const low = pw.toLowerCase();
  const local = email.split("@")[0]?.toLowerCase();
  return [
    { ok: pw.length >= 10, label: "At least 10 characters" },
    { ok: classes >= 3, label: "Three of: lowercase, uppercase, number, symbol" },
    { ok: !(username && low.includes(username.toLowerCase())) && !(local && local.length > 2 && low.includes(local)), label: "Doesn't contain your username or email" },
  ];
}

export function passwordScore(pw: string): number {
  if (!pw) return 0;
  let s = 0;
  if (pw.length >= 10) s++;
  if (pw.length >= 14) s++;
  s += Math.max(0, [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(pw)).length - 2);
  if (/(.)\1\1/.test(pw) || /password|qwerty|123456/i.test(pw)) s = Math.max(0, s - 2);
  return Math.min(4, s);
}
