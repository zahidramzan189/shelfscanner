"use client";

import { useEffect } from "react";
import { Button } from "@/components/ui/Button";

export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => console.error(error), [error]);
  return (
    <main id="main" className="mx-auto flex min-h-[60vh] max-w-md flex-col justify-center px-5">
      <h1 className="text-2xl">This page hit an unexpected error</h1>
      <p className="mt-2 text-charcoal-400">Reload to try again. If it keeps happening, contact support{error.digest ? ` with reference ${error.digest}` : ""}.</p>
      <Button className="mt-6 self-start" onClick={reset}>
        Try again
      </Button>
    </main>
  );
}
