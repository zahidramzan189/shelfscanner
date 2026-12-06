"use client";

import Link from "next/link";
import { useRef } from "react";
import clsx from "clsx";
import { animate, motion, useMotionValue, useReducedMotion, useTransform, type MotionValue } from "framer-motion";
import { Book3D, type Book3DData } from "./Book3D";

type ShelfBook = Book3DData & { id: string };

/**
 * A row of 3D books standing on a shelf. Books sit slightly turned; hovering pulls one forward
 * and turns it to face you. Horizontally scrollable on small screens.
 */
export function Shelf3D({ books, width = 120, dark, caption }: { books: ShelfBook[]; width?: number; dark?: boolean; caption?: (b: ShelfBook) => React.ReactNode }) {
  return (
    <div className="relative">
      <div className="-mx-2 flex snap-x gap-6 overflow-x-auto px-2 pb-2 pt-6 [scrollbar-width:none]">
        {books.map((b, i) => (
          <ShelfItem key={b.id} book={b} width={width} index={i} dark={dark} caption={caption?.(b)} />
        ))}
      </div>
      <div className={clsx("relative -mt-3 h-4 rounded-sm", dark ? "bg-gradient-to-b from-[#2a3550] to-[#121a2c]" : "bg-gradient-to-b from-[#d9d3c3] to-[#bdb5a1]")} aria-hidden>
        <div className={clsx("absolute inset-x-0 top-full h-6 blur-md", dark ? "bg-black/40" : "bg-black/10")} />
      </div>
    </div>
  );
}

function ShelfItem({ book, width, index, dark, caption }: { book: ShelfBook; width: number; index: number; dark?: boolean; caption?: React.ReactNode }) {
  const lift = useMotionValue(0);
  const reduce = useReducedMotion();
  const ref = useRef<HTMLAnchorElement>(null);
  return (
    <motion.div
      className="shrink-0 snap-start"
      initial={{ opacity: 0, y: 30, rotateX: -20 }}
      whileInView={{ opacity: 1, y: 0, rotateX: 0 }}
      viewport={{ once: true, margin: "-40px" }}
      transition={{ delay: Math.min(index, 8) * 0.06, type: "spring", stiffness: 120, damping: 16 }}
      style={{ width }}
    >
      <Link
        ref={ref}
        href={`/books/${book.id}`}
        className="group block focus-visible:outline-offset-8"
        onMouseEnter={() => !reduce && animate(lift, 1, { type: "spring", stiffness: 260, damping: 20 })}
        onMouseLeave={() => animate(lift, 0, { type: "spring", stiffness: 260, damping: 20 })}
        onFocus={() => animate(lift, 1)}
        onBlur={() => animate(lift, 0)}
      >
        <motion.div style={{ y: useMotionValueTransform(lift, (v) => -v * 14) }}>
          <Book3D book={book} width={width} mode="tilt" restY={-28} restX={4} />
        </motion.div>
        <p className={clsx("mt-5 line-clamp-2 font-serif text-[15px] leading-snug group-hover:underline", dark ? "text-white" : "text-ink")}>{book.title}</p>
        <p className={clsx("mt-0.5 line-clamp-1 text-xs", dark ? "text-ink-300" : "text-charcoal-400")}>{book.authors.map((a) => a.name).join(", ")}</p>
        {caption && <div className="mt-1.5">{caption}</div>}
      </Link>
    </motion.div>
  );
}

function useMotionValueTransform(v: MotionValue<number>, f: (n: number) => number) {
  return useTransform(v, f);
}
