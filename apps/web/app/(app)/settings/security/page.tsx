"use client";

import { useState } from "react";
import { CheckCircle2, Laptop, MailWarning } from "lucide-react";
import { api, ApiError, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/hooks/useApi";
import { passwordChecks, relativeTime } from "@/lib/format";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Badge, PageHeader, SkeletonList } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { PasswordStrength } from "@/features/auth/PasswordStrength";

interface Session { id: string; user_agent: string | null; ip_address: string | null; created_at: string; last_used_at: string; current: boolean }

function describeAgent(ua: string | null): string {
  if (!ua) return "Unknown device";
  const browser = /Edg\//.test(ua) ? "Edge" : /Chrome\//.test(ua) ? "Chrome" : /Firefox\//.test(ua) ? "Firefox" : /Safari\//.test(ua) ? "Safari" : "Browser";
  const os = /Windows/.test(ua) ? "Windows" : /Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "iOS" : /Mac OS/.test(ua) ? "macOS" : /Linux/.test(ua) ? "Linux" : "";
  return os ? `${browser} on ${os}` : browser;
}

export default function SecurityPage() {
  const { user } = useAuth();
  const toast = useToast();
  const sessions = useApi<Session[]>("/auth/sessions");
  const [f, setF] = useState({ current_password: "", new_password: "", confirm_password: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [sending, setSending] = useState(false);

  async function change(e: React.FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!f.current_password) errs.current_password = "Enter your current password.";
    if (passwordChecks(f.new_password, user?.username, user?.email).some((c) => !c.ok)) errs.new_password = "Choose a password that meets every requirement.";
    if (f.new_password !== f.confirm_password) errs.confirm_password = "Passwords don't match.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setSaving(true);
    try {
      await api("/auth/change-password", { method: "POST", body: f });
      toast("Password changed. Other devices were signed out.");
      setF({ current_password: "", new_password: "", confirm_password: "" });
      void sessions.reload();
    } catch (err) {
      if (err instanceof ApiError && err.code === "invalid_password") setErrors({ current_password: err.message });
      else toast(errorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeader title="Security" />
      <section className="mb-12 max-w-xl">
        <h2 className="text-xl">Email</h2>
        {user?.email_verified ? (
          <p className="mt-2 flex items-center gap-2 text-cloth">
            <CheckCircle2 className="h-5 w-5" aria-hidden /> {user.email} is verified.
          </p>
        ) : (
          <div className="mt-2 space-y-3">
            <p className="flex items-center gap-2 text-brass-600">
              <MailWarning className="h-5 w-5" aria-hidden /> {user?.email} isn&apos;t verified yet.
            </p>
            <Button
              variant="secondary"
              loading={sending}
              onClick={async () => {
                setSending(true);
                try {
                  await api("/auth/resend-verification", { method: "POST" });
                  toast("Verification email sent");
                } catch (e) {
                  toast(errorMessage(e), "error");
                } finally {
                  setSending(false);
                }
              }}
            >
              Resend verification email
            </Button>
          </div>
        )}
      </section>

      <section className="mb-12 max-w-xl">
        <h2 className="text-xl">Change password</h2>
        <form onSubmit={change} noValidate className="mt-4 space-y-4">
          <Field label="Current password" type="password" autoComplete="current-password" value={f.current_password} onChange={(e) => setF({ ...f, current_password: e.target.value })} error={errors.current_password} />
          <Field label="New password" type="password" autoComplete="new-password" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} error={errors.new_password} />
          <PasswordStrength password={f.new_password} username={user?.username} email={user?.email} />
          <Field label="Confirm new password" type="password" autoComplete="new-password" value={f.confirm_password} onChange={(e) => setF({ ...f, confirm_password: e.target.value })} error={errors.confirm_password} />
          <Button type="submit" loading={saving}>
            Change password
          </Button>
        </form>
      </section>

      <section className="max-w-2xl">
        <div className="flex items-center justify-between">
          <h2 className="text-xl">Signed-in devices</h2>
          {(sessions.data?.length ?? 0) > 1 && (
            <Button
              variant="ghost"
              size="sm"
              onClick={async () => {
                await api("/auth/sessions/revoke-others", { method: "POST" }).catch((e) => toast(errorMessage(e), "error"));
                toast("Other devices signed out");
                void sessions.reload();
              }}
            >
              Sign out all other devices
            </Button>
          )}
        </div>
        {sessions.loading ? (
          <SkeletonList rows={2} />
        ) : (
          <ul className="mt-4 divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white">
            {sessions.data?.map((s) => (
              <li key={s.id} className="flex items-center gap-4 p-4">
                <Laptop className="h-5 w-5 text-charcoal-400" aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-ink">
                    {describeAgent(s.user_agent)} {s.current && <Badge tone="good">This device</Badge>}
                  </p>
                  <p className="text-xs text-charcoal-400">
                    {s.ip_address ?? "Unknown IP"}, last active {relativeTime(s.last_used_at)}
                  </p>
                </div>
                {!s.current && (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={async () => {
                      await api(`/auth/sessions/${s.id}`, { method: "DELETE" }).catch((e) => toast(errorMessage(e), "error"));
                      void sessions.reload();
                    }}
                  >
                    Sign out
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
