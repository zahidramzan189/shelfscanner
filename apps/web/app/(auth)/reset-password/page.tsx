"use client";

import Link from "next/link";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api, ApiError, errorMessage } from "@/lib/api";
import { passwordChecks } from "@/lib/format";
import { Field } from "@/components/ui/Field";
import { Button } from "@/components/ui/Button";
import { PasswordStrength } from "@/features/auth/PasswordStrength";

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!token)
    return (
      <p className="mt-6 text-charcoal-400">
        This page needs the link from your reset email.{" "}
        <Link href="/forgot-password" className="link">
          Request a new link
        </Link>
      </p>
    );

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (passwordChecks(password).some((c) => !c.ok)) return setError("Choose a password that meets every requirement.");
    if (password !== confirm) return setError("Passwords don't match.");
    setLoading(true);
    setError(null);
    try {
      await api("/auth/reset-password", { method: "POST", body: { token, password, confirm_password: confirm } });
      router.push("/login?reset=1");
    } catch (err) {
      setError(err instanceof ApiError && err.code === "invalid_token" ? "This link is invalid or has expired. Request a new one." : errorMessage(err));
    } finally {
      setLoading(false);
    }
  }
  return (
    <form onSubmit={submit} noValidate className="mt-8 space-y-4">
      {error && (
        <p role="alert" className="rounded-lg bg-danger-100 px-3 py-2 text-sm text-danger">
          {error}
        </p>
      )}
      <Field label="New password" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      <PasswordStrength password={password} />
      <Field label="Confirm new password" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      <Button type="submit" loading={loading} className="w-full" size="lg">
        Save new password
      </Button>
    </form>
  );
}

export default function ResetPassword() {
  return (
    <>
      <h1 className="text-3xl">Choose a new password</h1>
      <p className="mt-2 text-charcoal-400">Saving signs you out on every device.</p>
      <Suspense>
        <ResetForm />
      </Suspense>
    </>
  );
}
