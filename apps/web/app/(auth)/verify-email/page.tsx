"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ButtonLink } from "@/components/ui/Button";
import type { User } from "@/types";

function Verify() {
  const token = useSearchParams().get("token");
  const { user, setUser } = useAuth();
  const [state, setState] = useState<"working" | "ok" | "error">(token ? "working" : "error");
  const [message, setMessage] = useState(token ? "" : "This page needs the link from your verification email.");
  const ran = useRef(false);

  useEffect(() => {
    if (!token || ran.current) return;
    ran.current = true;
    api<User>("/auth/verify-email", { method: "POST", body: { token } })
      .then((u) => {
        if (user && user.id === u.id) setUser(u);
        setState("ok");
      })
      .catch((e) => {
        setState("error");
        setMessage(errorMessage(e));
      });
  }, [token, user, setUser]);

  if (state === "working")
    return (
      <p className="flex items-center gap-2 text-charcoal-400">
        <Loader2 className="h-5 w-5 animate-spin" aria-hidden /> Verifying your email…
      </p>
    );
  if (state === "ok")
    return (
      <div className="space-y-6">
        <p className="flex items-center gap-2 text-lg text-cloth">
          <CheckCircle2 className="h-6 w-6" aria-hidden /> Email verified.
        </p>
        <ButtonLink href={user ? "/scan" : "/login"}>{user ? "Scan a book" : "Sign in"}</ButtonLink>
      </div>
    );
  return (
    <div className="space-y-6">
      <p className="flex items-start gap-2 text-danger">
        <XCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden /> {message}
      </p>
      <p className="text-sm text-charcoal-400">Signed in? You can send a fresh link from Security settings.</p>
      <ButtonLink href={user ? "/settings/security" : "/login"} variant="secondary">
        {user ? "Go to security settings" : "Sign in"}
      </ButtonLink>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <>
      <h1 className="mb-8 text-3xl">Verify your email</h1>
      <Suspense>
        <Verify />
      </Suspense>
    </>
  );
}
