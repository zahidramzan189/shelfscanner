"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Check, Loader2 } from "lucide-react";

export const STAGE_LABELS: Record<string, string> = {
  upload: "Uploading photo",
  decode_validate: "Checking the image",
  preprocess_detect: "Finding and straightening the cover",
  visual_search: "Comparing the cover visually",
  ocr: "Reading text on the cover",
  candidate_generation: "Gathering candidates",
  geometric_verification: "Matching keypoints",
  fusion_ranking: "Weighing the evidence",
};

/**
 * While the request runs, stages are shown as "working" (we don't fake per-stage progress).
 * Once the server responds, the real stage list and timings from the pipeline replace it.
 */
export function StageReadout({ phase, stages }: { phase: "idle" | "uploading" | "recognizing" | "done"; stages: { stage: string; ms: number }[] }) {
  if (phase === "idle") return null;
  const rows =
    phase === "done"
      ? [{ stage: "upload", ms: -1 }, ...stages]
      : [
          { stage: "upload", ms: phase === "uploading" ? NaN : -1 },
          ...(phase === "recognizing" ? [{ stage: "__running", ms: NaN }] : []),
        ];
  return (
    <div className="glass p-5 text-sm text-ink-300" aria-live="polite">
      <ul className="space-y-2">
        <AnimatePresence initial={false}>
          {rows.map((r, i) => (
            <motion.li key={r.stage} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: phase === "done" ? i * 0.07 : 0 }} className="flex items-center gap-3">
              {Number.isNaN(r.ms) ? <Loader2 className="h-4 w-4 animate-spin text-brass" aria-hidden /> : <Check className="h-4 w-4 text-[#5FC2A6]" aria-hidden />}
              <span className="flex-1 text-white">{r.stage === "__running" ? "Recognising: cover detection, OCR and matching" : STAGE_LABELS[r.stage] ?? r.stage}</span>
              {r.ms >= 0 && <span className="tabular-nums text-ink-300">{r.ms < 1 ? "<1" : Math.round(r.ms)} ms</span>}
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
    </div>
  );
}
