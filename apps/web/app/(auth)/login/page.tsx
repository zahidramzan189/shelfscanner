"use client";

import Link from "next/link";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api, ApiError, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Field } from "@/components/ui/Field";
import { Button } from "@/components/ui/Button";
import type { User } from "@/types";

function safeNext(next: string | null): string {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard";
}

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const { setUser } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!identifier.trim() || !password) {
      setError("Enter your email or username and your password.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const user = await api<User>("/auth/login", { method: "POST", body: { identifier, password, remember_me: remember } });
      setUser(user);
      router.push(user.onboarding_completed ? safeNext(params.get("next")) : "/onboarding");
      router.refresh();
    } catch (err) {
      setError(err instanceof ApiError && err.status === 429 ? "Too many attempts. Wait a minute and try again." : errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      {params.get("reset") && <p className="rounded-lg bg-cloth-100 px-3 py-2 text-sm text-cloth-600">Password updated. Sign in with your new password.</p>}
      {error && (
        <p role="alert" className="rounded-lg bg-danger-100 px-3 py-2 text-sm text-danger">
          {error}
        </p>
      )}
      <Field label="Email or username" autoComplete="username" value={identifier} onChange={(e) => setIdentifier(e.target.value)} required />
      <Field
        label="Password"
        type="password"
        autoComplete="current-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        required
        hint={
          <Link href="/forgot-password" className="link">
            Forgot your password?
          </Link>
        }
      />
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} className="h-4 w-4 rounded border-paper-300 accent-cloth" />
        Keep me signed in for 30 days
      </label>
      <Button type="submit" loading={loading} className="w-full" size="lg">
        Sign in
      </Button>
    </form>
  );
}

export default function LoginPage() {
  return (
    <>
      <h1 className="text-3xl">Sign in</h1>
      <p className="mb-8 mt-2 text-charcoal-400">
        New here?{" "}
        <Link href="/register" className="link">
          Create an account
        </Link>
      </p>
      <Suspense>
        <LoginForm />
      </Suspense>
    </>
  );
}
