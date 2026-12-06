"use client";

import { useEffect, useState } from "react";

const cache = new Map<string, string>();

/** Deterministic fallback colour for books without a cover. */
export function clothFor(title: string): string {
  const palette = ["#14213D", "#1F6F5C", "#5B2A3A", "#3A4A2B", "#2B3D66", "#6B4E23", "#24272E"];
  let h = 0;
  for (const c of title) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return palette[h % palette.length];
}

/** Average colour of a (same-origin) cover image, used to paint the 3D spine and page glow. */
export function useCoverColor(src: string | null | undefined, fallback: string): string {
  const [color, setColor] = useState<string>(() => (src && cache.get(src)) || fallback);
  useEffect(() => {
    if (!src) return setColor(fallback);
    const hit = cache.get(src);
    if (hit) return setColor(hit);
    let alive = true;
    const img = new Image();
    img.decoding = "async";
    img.onload = () => {
      try {
        const c = document.createElement("canvas");
        c.width = c.height = 8;
        const ctx = c.getContext("2d", { willReadFrequently: true })!;
        ctx.drawImage(img, 0, 0, 8, 8);
        const d = ctx.getImageData(0, 0, 8, 8).data;
        let r = 0, g = 0, b = 0;
        for (let i = 0; i < d.length; i += 4) { r += d[i]; g += d[i + 1]; b += d[i + 2]; }
        const n = d.length / 4;
        // darken slightly so the spine reads as a shaded side of the cover
        const out = `rgb(${Math.round((r / n) * 0.72)}, ${Math.round((g / n) * 0.72)}, ${Math.round((b / n) * 0.72)})`;
        cache.set(src, out);
        if (alive) setColor(out);
      } catch {
        /* cross-origin or decode issue: keep fallback */
      }
    };
    img.src = src;
    return () => { alive = false; };
  }, [src, fallback]);
  return color;
}
