"use client";

import Link from "next/link";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { Field } from "@/components/ui/Field";
import { Button } from "@/components/ui/Button";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return setError("Enter the email address you signed up with.");
    setLoading(true);
    setError(null);
    try {
      await api("/auth/forgot-password", { method: "POST", body: { email } });
      setSent(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <h1 className="text-3xl">Reset your password</h1>
      {sent ? (
        <div className="mt-6 space-y-4">
          <p className="rounded-lg bg-cloth-100 px-4 py-3 text-cloth-600">
            If an account exists for <strong>{email}</strong>, a reset link is on its way. It expires in 30 minutes.
          </p>
          <Link href="/login" className="link">
            Back to sign in
          </Link>
        </div>
      ) : (
        <form onSubmit={submit} noValidate className="mt-8 space-y-5">
          <p className="text-charcoal-400">Enter your email and we&apos;ll send you a link to choose a new password.</p>
          <Field label="Email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} error={error ?? undefined} />
          <Button type="submit" loading={loading} className="w-full" size="lg">
            Send reset link
          </Button>
          <Link href="/login" className="link block text-sm">
            Back to sign in
          </Link>
        </form>
      )}
    </>
  );
}
