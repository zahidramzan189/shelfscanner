"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { animate, motion, useMotionValue, useReducedMotion, useTransform, type MotionValue } from "framer-motion";
import type { BookCard } from "@/types";

/**
 * Covers arranged on a slowly turning 3D cylinder. Drag to spin; pauses on hover.
 * Each cover is a single transformed element, so even 20 covers stay at 60 fps.
 */
export function CoverRing({ books, cardWidth = 150, onPick }: { books: BookCard[]; cardWidth?: number; onPick?: (b: BookCard) => void }) {
  const n = Math.max(books.length, 1);
  const radius = Math.max(260, Math.round((cardWidth * 1.25 * n) / (2 * Math.PI)));
  const rot = useMotionValue(0);
  const reduce = useReducedMotion();
  const [paused, setPaused] = useState(false);
  const drag = useRef<{ x: number; r: number } | null>(null);

  useEffect(() => {
    if (reduce || paused || drag.current) return;
    const c = animate(rot, rot.get() - 360, { duration: 70, ease: "linear", repeat: Infinity });
    return () => c.stop();
  }, [reduce, paused, rot]);

  return (
    <div
      className="relative mx-auto h-[340px] w-full cursor-grab touch-pan-y select-none active:cursor-grabbing sm:h-[380px]"
      style={{ perspective: 1100 }}
      onPointerEnter={() => setPaused(true)}
      onPointerLeave={() => { setPaused(false); drag.current = null; }}
      onPointerDown={(e) => { drag.current = { x: e.clientX, r: rot.get() }; }}
      onPointerMove={(e) => { if (drag.current) rot.set(drag.current.r + (e.clientX - drag.current.x) * 0.25); }}
      onPointerUp={() => { drag.current = null; }}
      aria-label="Books from the catalog"
    >
      <motion.div
        className="absolute left-1/2 top-1/2"
        style={{ transformStyle: "preserve-3d", z: -radius, rotateX: -6, rotateY: rot, x: "-50%", y: "-50%", width: cardWidth, height: cardWidth * 1.5 }}
      >
        {books.map((b, i) => (
          <RingCard key={b.id} book={b} angle={(360 / n) * i} radius={radius} width={cardWidth} rot={rot} onPick={onPick} />
        ))}
      </motion.div>
    </div>
  );
}

function RingCard({ book, angle, radius, width, rot, onPick }: { book: BookCard; angle: number; radius: number; width: number; rot: MotionValue<number>; onPick?: (b: BookCard) => void }) {
  // dim covers on the far side of the ring for depth
  const brightness = useTransform(rot, (r) => {
    const a = (((angle + r) % 360) + 360) % 360;
    const facing = Math.cos((a * Math.PI) / 180);
    return `brightness(${0.45 + 0.55 * Math.max(facing, 0)})`;
  });
  const src = book.thumbnail_url ?? book.cover_url;
  const inner = (
    <motion.div className="h-full w-full overflow-hidden rounded-md shadow-[0_20px_40px_-12px_rgba(0,0,0,.6)]" style={{ filter: brightness }}>
      {src ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={src} alt={`Cover of ${book.title}`} draggable={false} className="h-full w-full object-cover" />
      ) : (
        <div className="flex h-full items-end bg-ink-700 p-3 font-serif text-sm text-white">{book.title}</div>
      )}
    </motion.div>
  );
  return (
    <div className="absolute inset-0 [backface-visibility:hidden]" style={{ transform: `rotateY(${angle}deg) translateZ(${radius}px)`, width, height: width * 1.5 }}>
      {onPick ? (
        <button className="h-full w-full" onClick={() => onPick(book)} aria-label={book.title}>{inner}</button>
      ) : (
        <Link href={`/books/${book.id}`} className="block h-full w-full" draggable={false} aria-label={book.title}>{inner}</Link>
      )}
    </div>
  );
}
