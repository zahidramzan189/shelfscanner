"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/hooks/useApi";
import { PageHeader } from "@/components/ui/States";
import { Aurora, TiltCard } from "@/components/fx/Effects";
import { ButtonLink } from "@/components/ui/Button";
import { Viewfinder } from "@/features/scanner/Viewfinder";
import { StageReadout } from "@/features/scanner/StageReadout";
import type { Scan } from "@/types";

export default function ScanPage() {
  const router = useRouter();
  const { user } = useAuth();
  const { data: cfg } = useApi<{ max_upload_mb: number }>("/config/public");
  const [phase, setPhase] = useState<"idle" | "uploading" | "recognizing" | "done">("idle");
  const [stages, setStages] = useState<{ stage: string; ms: number }[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function handle(file: File) {
    setError(null);
    setStages([]);
    setPhase("uploading");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const uploaded = await api<Scan>("/scanner/upload", { method: "POST", body: fd });
      setPhase("recognizing");
      const result = await api<Scan>("/scanner/recognize", { method: "POST", body: { scan_id: uploaded.id } });
      setStages(result.details?.stages ?? []);
      setPhase("done");
      setTimeout(() => router.push(`/scan/${result.id}`), 900);
    } catch (e) {
      setPhase("idle");
      setError(e instanceof ApiError && e.status === 429 ? "You've reached the hourly scan limit. Try again later." : errorMessage(e));
    }
  }

  if (user && !user.email_verified)
    return (
      <>
        <PageHeader title="Scan a book" />
        <p className="max-w-lg text-charcoal-400">Verify your email first. The link is in your inbox, and you can resend it from the banner above.</p>
        <ButtonLink href="/settings/security" variant="secondary" className="mt-6">
          Security settings
        </ButtonLink>
      </>
    );

  return (
    <section className="dark-surface relative -mx-4 -mt-8 min-h-[calc(100vh-4rem)] overflow-hidden bg-ink-900 px-5 pb-16 pt-10 text-white sm:-mx-6 sm:px-10 lg:mx-0 lg:mt-0 lg:min-h-0 lg:rounded-3xl">
      <Aurora intensity={0.6} />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-[45%] [perspective:600px]" aria-hidden>
        <div className="floor-grid absolute inset-x-[-50%] top-0 h-[200%]" />
      </div>
      <div className="relative">
        <h1 className="font-serif text-3xl text-white sm:text-4xl">Scan a book</h1>
        <p className="mt-2 max-w-xl text-ink-300">Photograph the front cover. You&apos;ll see what was matched, how confident the match is, and why.</p>
      </div>
      <div className="relative mt-10 grid gap-10 lg:grid-cols-[1fr_380px] lg:items-start">
        <TiltCard max={5} glare={false} className="rounded-2xl">
          <Viewfinder onImage={handle} busy={phase === "uploading" || phase === "recognizing"} maxMb={cfg?.max_upload_mb ?? 10} />
        </TiltCard>
        <div className="space-y-5">
          {error && (
            <p role="alert" className="rounded-xl border border-danger/40 bg-danger/15 px-4 py-3 text-sm text-[#F5B4AE]">
              {error}
            </p>
          )}
          {phase === "idle" ? (
            <div className="glass space-y-3 p-5 text-sm text-ink-300">
              <h2 className="font-serif text-lg text-white">For the best match</h2>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>Lay the book flat in even light and avoid reflections.</li>
                <li>Keep the whole front cover in the frame.</li>
                <li>If there&apos;s an ISBN on the back, a second photo of it helps with books we don&apos;t know yet.</li>
              </ul>
            </div>
          ) : (
            <StageReadout phase={phase} stages={stages} />
          )}
        </div>
      </div>
    </section>
  );
}
