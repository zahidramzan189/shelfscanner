"use client";

import Link from "next/link";
import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { PageHeader, Skeleton } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { PreferencesForm } from "@/features/preferences/PreferencesForm";
import type { Preferences } from "@/types";

interface NotifPrefs { email_security: boolean; email_reading_reminders: boolean; inapp_reading_reminders: boolean; inapp_product_updates: boolean }

const NOTIF_LABELS: [keyof NotifPrefs, string, string][] = [
  ["email_security", "Security emails", "Password changes and account lockouts. Recommended."],
  ["email_reading_reminders", "Reading reminder emails", "A weekly nudge when a book has been in progress for a while."],
  ["inapp_reading_reminders", "Reading reminders in the app", "Reminders and goal check-ins in your notification list."],
  ["inapp_product_updates", "New features", "Short notes when something new ships."],
];

export default function SettingsPage() {
  const toast = useToast();
  const prefs = useApi<Preferences>("/users/me/preferences");
  const notif = useApi<NotifPrefs>("/notifications/preferences");
  const [saving, setSaving] = useState(false);

  return (
    <>
      <PageHeader title="Settings" />
      <Link href="/settings/security" className="panel mb-12 flex items-center gap-4 p-5 hover:border-paper-300">
        <ShieldCheck className="h-6 w-6 text-cloth" aria-hidden />
        <div>
          <p className="font-medium text-ink">Security</p>
          <p className="text-sm text-charcoal-400">Password, email verification and signed-in devices</p>
        </div>
      </Link>

      <section className="max-w-2xl" aria-labelledby="reading-prefs">
        <h2 id="reading-prefs" className="text-xl">
          Reading preferences
        </h2>
        <p className="mb-6 mt-1 text-sm text-charcoal-400">Used for recommendations, especially before your library has many books in it.</p>
        {prefs.data ? (
          <PreferencesForm
            initial={prefs.data}
            submitLabel="Save preferences"
            saving={saving}
            onSubmit={async (p) => {
              setSaving(true);
              try {
                prefs.setData(await api<Preferences>("/users/me/preferences", { method: "PATCH", body: p }));
                toast("Preferences saved. Recommendations updated.");
              } catch (e) {
                toast(errorMessage(e), "error");
              } finally {
                setSaving(false);
              }
            }}
          />
        ) : (
          <Skeleton className="h-64 w-full" />
        )}
      </section>

      <section id="notifications" className="mt-16 max-w-2xl" aria-labelledby="notif-prefs">
        <h2 id="notif-prefs" className="text-xl">
          Notifications
        </h2>
        {notif.data ? (
          <ul className="mt-4 divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white">
            {NOTIF_LABELS.map(([key, label, desc]) => (
              <li key={key} className="flex items-center justify-between gap-4 p-4">
                <div>
                  <p className="font-medium text-ink">{label}</p>
                  <p className="text-sm text-charcoal-400">{desc}</p>
                </div>
                <button
                  role="switch"
                  aria-checked={notif.data![key]}
                  aria-label={label}
                  onClick={async () => {
                    const next = { ...notif.data!, [key]: !notif.data![key] };
                    notif.setData(next);
                    try {
                      await api("/notifications/preferences", { method: "PATCH", body: { [key]: next[key] } });
                    } catch (e) {
                      notif.setData({ ...next, [key]: !next[key] });
                      toast(errorMessage(e), "error");
                    }
                  }}
                  className={`relative h-6 w-11 shrink-0 rounded-full transition-colors ${notif.data![key] ? "bg-cloth" : "bg-paper-300"}`}
                >
                  <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-transform ${notif.data![key] ? "translate-x-[22px]" : "translate-x-0.5"}`} />
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <Skeleton className="mt-4 h-48 w-full" />
        )}
      </section>
    </>
  );
}
