"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/hooks/useApi";
import { useToast } from "@/components/ui/Toast";
import { Skeleton } from "@/components/ui/States";
import { PreferencesForm } from "@/features/preferences/PreferencesForm";
import type { Preferences } from "@/types";

export default function Onboarding() {
  const router = useRouter();
  const toast = useToast();
  const { user, refresh } = useAuth();
  const { data } = useApi<Preferences>("/users/me/preferences");
  const [saving, setSaving] = useState(false);

  async function save(p: Preferences, skip = false) {
    setSaving(true);
    try {
      await api("/users/me/preferences", { method: "PATCH", body: skip ? { onboarding_completed: true } : { ...p, onboarding_completed: true } });
      await refresh();
      router.push("/dashboard");
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-3xl sm:text-4xl">Welcome, {user?.full_name.split(" ")[0]}</h1>
      <p className="mb-10 mt-2 text-charcoal-400">A few answers help us suggest books before you&apos;ve scanned anything. Everything is optional and you can change it later in Settings.</p>
      {data ? <PreferencesForm initial={data} submitLabel="Save and continue" saving={saving} onSubmit={(p) => save(p)} /> : <Skeleton className="h-80 w-full" />}
      <button className="mt-4 text-sm text-charcoal-400 underline-offset-4 hover:underline" onClick={() => data && save(data, true)} disabled={saving}>
        Skip for now
      </button>
    </div>
  );
}
