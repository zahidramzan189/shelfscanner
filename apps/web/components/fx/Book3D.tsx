"use client";

import { useRef } from "react";
import clsx from "clsx";
import { animate, motion, useMotionTemplate, useMotionValue, useReducedMotion, useSpring, useTransform } from "framer-motion";
import { clothFor, useCoverColor } from "./useCoverColor";

export interface Book3DData {
  title: string;
  authors: { name: string }[];
  cover_url: string | null;
  thumbnail_url?: string | null;
}

interface Props {
  book: Book3DData;
  /** rendered width of the front cover in px; height is 1.5×, thickness ~16% */
  width?: number;
  /** "tilt": follows the pointer · "drag": drag to spin with inertia · "none": static pose */
  mode?: "tilt" | "drag" | "none";
  /** resting angle (deg) — slightly turned books show their spine and read as 3D */
  restY?: number;
  restX?: number;
  float?: boolean;
  shadow?: boolean;
  className?: string;
  priority?: boolean;
  children?: React.ReactNode; // overlays on the front cover (e.g. scan beam)
}

/**
 * A real 3D book built from six CSS-transformed faces: cover, back, spine and three page edges.
 * GPU-composited transforms only (no layout work per frame); honours prefers-reduced-motion.
 */
export function Book3D({ book, width = 180, mode = "tilt", restY = -24, restX = 6, float, shadow = true, className, priority, children }: Props) {
  const height = Math.round(width * 1.5);
  const depth = Math.max(14, Math.round(width * 0.16));
  const src = book.cover_url ?? book.thumbnail_url ?? null;
  const base = clothFor(book.title);
  const spine = useCoverColor(src, base);
  const reduce = useReducedMotion();

  const rx = useMotionValue(restX);
  const ry = useMotionValue(restY);
  const sx = useSpring(rx, { stiffness: 140, damping: 18, mass: 0.6 });
  const sy = useSpring(ry, { stiffness: 140, damping: 18, mass: 0.6 });
  const glareX = useTransform(sy, [-60, 60], [90, 10]);
  const glare = useMotionTemplate`linear-gradient(105deg, transparent ${useTransform(glareX, (v) => v - 25)}%, rgba(255,255,255,.28) ${glareX}%, transparent ${useTransform(glareX, (v) => v + 25)}%)`;
  const ref = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number; ry: number; rx: number } | null>(null);

  const onMove = (e: React.PointerEvent) => {
    if (reduce || mode === "none") return;
    if (mode === "drag") {
      if (!drag.current) return;
      ry.set(drag.current.ry + (e.clientX - drag.current.x) * 0.6);
      rx.set(Math.max(-25, Math.min(25, drag.current.rx - (e.clientY - drag.current.y) * 0.3)));
      return;
    }
    const r = ref.current!.getBoundingClientRect();
    const px = (e.clientX - r.left) / r.width - 0.5;
    const py = (e.clientY - r.top) / r.height - 0.5;
    ry.set(restY + px * 50);
    rx.set(restX - py * 22);
  };
  const reset = () => {
    if (mode === "drag") {
      drag.current = null;
      // settle to the nearest "front-ish" angle so it never rests showing the back
      const turns = Math.round((ry.get() - restY) / 360);
      animate(ry, restY + turns * 360, { type: "spring", stiffness: 60, damping: 14 });
      animate(rx, restX, { type: "spring", stiffness: 80, damping: 14 });
      return;
    }
    rx.set(restX);
    ry.set(restY);
  };

  const face = "absolute left-0 top-0 [backface-visibility:hidden]";

  return (
    <div
      ref={ref}
      className={clsx("relative select-none", mode === "drag" && "cursor-grab touch-pan-y active:cursor-grabbing", className)}
      style={{ width, height, perspective: width * 6 }}
      onPointerMove={onMove}
      onPointerLeave={mode === "tilt" ? reset : undefined}
      onPointerDown={(e) => {
        if (mode !== "drag" || reduce) return;
        (e.target as Element).setPointerCapture?.(e.pointerId);
        drag.current = { x: e.clientX, y: e.clientY, ry: ry.get(), rx: rx.get() };
      }}
      onPointerUp={mode === "drag" ? reset : undefined}
      role="img"
      aria-label={`Cover of ${book.title}`}
    >
      {shadow && (
        <motion.div
          aria-hidden
          className="absolute -bottom-5 left-1/2 h-6 -translate-x-1/2 rounded-[50%] bg-black/35 blur-md"
          style={{ width: width * 0.95 }}
          animate={float && !reduce ? { scaleX: [1, 0.86, 1], opacity: [0.55, 0.35, 0.55] } : undefined}
          transition={{ duration: 5, repeat: Infinity, ease: "easeInOut" }}
        />
      )}
      <motion.div
        className="absolute inset-0"
        animate={float && !reduce ? { y: [0, -10, 0] } : undefined}
        transition={{ duration: 5, repeat: Infinity, ease: "easeInOut" }}
        style={{ transformStyle: "preserve-3d" }}
      >
        <motion.div className="absolute inset-0" style={{ rotateX: sx, rotateY: sy, transformStyle: "preserve-3d" }}>
          {/* front cover */}
          <div className={clsx(face, "overflow-hidden rounded-r-[4px] rounded-l-[2px]")} style={{ width, height, transform: `translateZ(${depth / 2}px)`, background: base }}>
            {src ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={src} alt="" draggable={false} className="h-full w-full object-cover" loading={priority ? "eager" : "lazy"} />
            ) : (
              <div className="flex h-full flex-col justify-between p-4 text-white">
                <span className="font-serif text-lg leading-snug">{book.title}</span>
                <span className="text-xs opacity-75">{book.authors.map((a) => a.name).join(", ")}</span>
              </div>
            )}
            {/* hinge shading + moving glare */}
            <span className="absolute inset-y-0 left-0 w-3 bg-gradient-to-r from-black/35 via-white/10 to-transparent" />
            <motion.span className="pointer-events-none absolute inset-0 mix-blend-soft-light" style={{ backgroundImage: glare }} />
            {children}
          </div>
          {/* back cover */}
          <div className={clsx(face, "rounded-l-[4px]")} style={{ width, height, background: spine, transform: `rotateY(180deg) translateZ(${depth / 2}px)` }} />
          {/* spine (left) */}
          <div
            className={clsx(face, "flex items-center justify-center overflow-hidden")}
            style={{ width: depth, height, background: `linear-gradient(90deg, rgba(0,0,0,.35), rgba(255,255,255,.08) 45%, rgba(0,0,0,.25)), ${spine}`, transform: `rotateY(-90deg) translateZ(${width / 2}px)`, left: (width - depth) / 2 }}
          >
            <span className="whitespace-nowrap font-serif text-[10px] tracking-wide text-white/85 [writing-mode:vertical-rl]" style={{ maxHeight: height - 16 }}>
              {book.title}
            </span>
          </div>
          {/* page block (right) */}
          <div
            className={face}
            style={{ width: depth, height: height - 6, top: 3, left: (width - depth) / 2, background: "repeating-linear-gradient(90deg, #f4f1e8 0 1px, #dcd6c6 1px 2px)", transform: `rotateY(90deg) translateZ(${width / 2 - 2}px)` }}
          />
          {/* top and bottom page edges */}
          <div className={face} style={{ width: width - 4, height: depth, left: 2, top: (height - depth) / 2, background: "repeating-linear-gradient(0deg, #f4f1e8 0 1px, #dcd6c6 1px 2px)", transform: `rotateX(90deg) translateZ(${height / 2 - 2}px)` }} />
          <div className={face} style={{ width: width - 4, height: depth, left: 2, top: (height - depth) / 2, background: "repeating-linear-gradient(0deg, #f4f1e8 0 1px, #dcd6c6 1px 2px)", transform: `rotateX(-90deg) translateZ(${height / 2 - 2}px)` }} />
        </motion.div>
      </motion.div>
    </div>
  );
}
