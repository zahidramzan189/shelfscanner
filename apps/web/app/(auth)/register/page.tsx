"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { validateRegistration } from "@/features/auth/validation";
import { Field } from "@/components/ui/Field";
import { Button } from "@/components/ui/Button";
import { PasswordStrength } from "@/features/auth/PasswordStrength";
import type { User } from "@/types";

export default function RegisterPage() {
  const router = useRouter();
  const { setUser } = useAuth();
  const [f, setF] = useState({ full_name: "", username: "", email: "", password: "", confirm_password: "", accept_terms: false });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const v = validateRegistration(f);
    setErrors(v);
    setFormError(null);
    if (Object.keys(v).length) return;
    setLoading(true);
    try {
      const user = await api<User>("/auth/register", { method: "POST", body: f });
      setUser(user);
      router.push("/onboarding");
      router.refresh();
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === "email_taken") setErrors({ email: err.message });
        else if (err.code === "username_taken") setErrors({ username: err.message });
        else if (Object.keys(err.fieldErrors()).length) setErrors(err.fieldErrors());
        else setFormError(err.message);
      } else setFormError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <h1 className="text-3xl">Create your account</h1>
      <p className="mb-8 mt-2 text-charcoal-400">
        Already have one?{" "}
        <Link href="/login" className="link">
          Sign in
        </Link>
      </p>
      <form onSubmit={submit} noValidate className="space-y-4">
        {formError && (
          <p role="alert" className="rounded-lg bg-danger-100 px-3 py-2 text-sm text-danger">
            {formError}
          </p>
        )}
        <Field label="Full name" autoComplete="name" value={f.full_name} onChange={set("full_name")} error={errors.full_name} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Username" autoComplete="username" value={f.username} onChange={set("username")} error={errors.username} />
          <Field label="Email" type="email" autoComplete="email" value={f.email} onChange={set("email")} error={errors.email} />
        </div>
        <Field label="Password" type="password" autoComplete="new-password" value={f.password} onChange={set("password")} error={errors.password} />
        <PasswordStrength password={f.password} username={f.username} email={f.email} />
        <Field label="Confirm password" type="password" autoComplete="new-password" value={f.confirm_password} onChange={set("confirm_password")} error={errors.confirm_password} />
        <div>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" checked={f.accept_terms} onChange={set("accept_terms")} className="mt-0.5 h-4 w-4 accent-cloth" aria-invalid={!!errors.accept_terms} />
            <span>
              I agree to the{" "}
              <Link href="/terms" className="link" target="_blank">
                terms and privacy policy
              </Link>
            </span>
          </label>
          {errors.accept_terms && <p className="mt-1 text-xs font-medium text-danger">{errors.accept_terms}</p>}
        </div>
        <Button type="submit" loading={loading} className="w-full" size="lg">
          Create account
        </Button>
      </form>
    </>
  );
}
