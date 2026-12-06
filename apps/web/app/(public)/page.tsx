"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { BookMarked, Bot, Camera, CheckCircle2, Fingerprint, LineChart, ScanText, Search, Shield, Sparkles } from "lucide-react";
import { useApi } from "@/hooks/useApi";
import { ButtonLink } from "@/components/ui/Button";
import { Book3D } from "@/components/fx/Book3D";
import { CoverRing } from "@/components/fx/CoverRing";
import { Aurora, Reveal, SplitHeadline, TiltCard } from "@/components/fx/Effects";
import { Shelf3D } from "@/components/fx/Shelf3D";
import type { BookCard, Paged } from "@/types";

/** The kinds of evidence the recogniser actually uses, shown in the order the pipeline produces them. */
const EVIDENCE = [
  { icon: Fingerprint, label: "Keypoints line up with a catalog cover" },
  { icon: ScanText, label: "Title and author read from the cover" },
  { icon: CheckCircle2, label: "Confident match" },
];

function HeroBook({ book }: { book: BookCard | null }) {
  const reduce = useReducedMotion();
  const [step, setStep] = useState(0);
  useEffect(() => {
    if (reduce) return setStep(EVIDENCE.length);
    const t = setInterval(() => setStep((s) => (s + 1) % (EVIDENCE.length + 2)), 1400);
    return () => clearInterval(t);
  }, [reduce]);
  const placeholder = { title: "ShelfScanner", authors: [{ name: "" }], cover_url: null };
  return (
    <div className="relative flex min-h-[460px] items-center justify-center">
      <div className="absolute h-[380px] w-[380px] rounded-full bg-brass/20 blur-3xl" aria-hidden />
      <Book3D book={book ?? placeholder} width={230} mode="tilt" restY={-26} restX={8} float priority>
        {!reduce && (
          <motion.div
            aria-hidden
            className="absolute inset-x-0 h-[3px] bg-brass shadow-[0_0_24px_6px_rgba(212,166,58,.7)]"
            animate={{ top: ["0%", "100%"], opacity: [0, 1, 1, 0] }}
            transition={{ duration: 2.2, repeat: Infinity, ease: "easeInOut", repeatDelay: 0.6 }}
          />
        )}
      </Book3D>
      <ul className="pointer-events-none absolute inset-0" aria-label="Evidence collected during a scan">
        {EVIDENCE.map((e, i) => {
          const pos = ["left-0 top-10 sm:-left-6", "right-0 top-[42%] sm:-right-4", "bottom-6 left-4 sm:left-2"][i];
          return (
            <AnimatePresence key={e.label}>
              {step > i && (
                <motion.li
                  initial={{ opacity: 0, y: 10, scale: 0.9 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.95 }}
                  transition={{ type: "spring", stiffness: 260, damping: 20 }}
                  className={`glass absolute flex items-center gap-2 px-3.5 py-2 text-sm text-white ${pos} ${i === 2 ? "!border-brass/50 !bg-brass/15" : ""}`}
                >
                  <e.icon className={i === 2 ? "h-4 w-4 text-brass" : "h-4 w-4 text-[#7FD8BE]"} aria-hidden />
                  {e.label}
                </motion.li>
              )}
            </AnimatePresence>
          );
        })}
      </ul>
    </div>
  );
}

const STEPS = [
  { title: "Photograph the cover", body: "Use your phone camera or upload a photo. It's checked, straightened and cleaned up." },
  { title: "Match it", body: "Keypoints on your photo are matched against every catalog cover under one perspective transform." },
  { title: "Read it", body: "OCR reads the title, author and any ISBN, and verifies the ISBN's checksum." },
  { title: "Decide together", body: "You see the evidence and a confidence level, then confirm, correct or reject." },
];

export default function Landing() {
  const { data } = useApi<Paged<BookCard>>("/books", { sort: "newest", size: 18 });
  const books = data?.items ?? [];
  const heroBook = books.find((b) => b.cover_url) ?? null;

  return (
    <>
      {/* HERO */}
      <section className="dark-surface relative overflow-hidden bg-ink-900 text-white">
        <Aurora />
        <div className="relative mx-auto grid max-w-6xl items-center gap-6 px-5 pb-16 pt-14 md:grid-cols-[1.1fr_1fr] md:pb-24 md:pt-20">
          <div>
            <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="glass mb-6 inline-flex items-center gap-2 px-3 py-1.5 text-sm text-ink-300">
              <Sparkles className="h-4 w-4 text-brass" aria-hidden /> Computer vision, OCR and recommendations in one app
            </motion.p>
            <SplitHeadline text="Point your camera at a book. Know what it is." className="font-serif text-[2.7rem] leading-[1.05] text-white sm:text-[3.8rem]" />
            <motion.p initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.6 }} className="mt-6 max-w-[34rem] text-lg leading-relaxed text-ink-300">
              ShelfScanner reads the cover, matches it against the catalog and shows how sure it is. Keep what you find, track your reading, and get
              suggestions that explain themselves.
            </motion.p>
            <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.75 }} className="mt-9 flex flex-wrap gap-3">
              <ButtonLink href="/register" variant="brass" size="lg" className="shine shadow-[0_10px_30px_-10px_rgba(212,166,58,.8)]">
                <Camera className="h-5 w-5" aria-hidden /> Scan your first book
              </ButtonLink>
              <ButtonLink href="/how-it-works" variant="ghost" size="lg" className="text-white hover:bg-white/10">
                How recognition works
              </ButtonLink>
            </motion.div>
          </div>
          <HeroBook book={heroBook} />
        </div>
      </section>

      {/* CATALOG RING */}
      <section className="dark-surface relative overflow-hidden bg-gradient-to-b from-ink-900 to-ink pb-20 text-white">
        <div className="mx-auto max-w-6xl px-5">
          <Reveal>
            <h2 className="max-w-xl font-serif text-3xl text-white sm:text-4xl">The catalog, all the way round</h2>
            <p className="mt-2 text-ink-300">These are the books in this deployment right now. Drag to spin, or click a cover to open it.</p>
          </Reveal>
        </div>
        {books.length > 4 ? <CoverRing books={books} /> : <div className="h-[340px]" />}
      </section>

      {/* HOW IT WORKS: a real sequence, so it's numbered */}
      <section className="mx-auto max-w-6xl px-5 py-24">
        <Reveal>
          <h2 className="max-w-2xl text-3xl sm:text-4xl">What happens in the two seconds after you take the photo</h2>
        </Reveal>
        <ol className="mt-14 grid gap-5 md:grid-cols-4">
          {STEPS.map((s, i) => (
            <Reveal key={s.title} delay={i * 0.08}>
              <TiltCard className="panel-lux h-full p-6">
                <span className="flex h-10 w-10 items-center justify-center rounded-full bg-ink font-serif text-lg text-brass" style={{ transform: "translateZ(30px)" }}>
                  {i + 1}
                </span>
                <h3 className="mt-5 text-xl" style={{ transform: "translateZ(20px)" }}>{s.title}</h3>
                <p className="mt-2 text-[15px] leading-relaxed text-charcoal-400">{s.body}</p>
              </TiltCard>
            </Reveal>
          ))}
        </ol>
      </section>

      {/* FEATURE BENTO */}
      <section className="border-y border-paper-200 bg-white/70 py-24">
        <div className="mx-auto grid max-w-6xl gap-5 px-5 md:grid-cols-3">
          <Reveal className="md:col-span-2 md:row-span-2">
            <TiltCard className="panel-lux h-full overflow-hidden p-7" max={4}>
              <BookMarked className="h-6 w-6 text-cloth" aria-hidden />
              <h3 className="mt-4 text-2xl">A library you&apos;ll keep up</h3>
              <p className="mt-2 max-w-md text-charcoal-400">Want to read, reading, finished. Log pages, rate, write notes, group books into collections and set a yearly goal that updates itself.</p>
              <div className="mt-6">{books.length > 0 && <Shelf3D books={books.slice(0, 6)} width={96} />}</div>
            </TiltCard>
          </Reveal>
          {[
            { icon: Sparkles, title: "Suggestions with reasons", body: "Content-based from day one, collaborative once there's activity. Each pick says why." },
            { icon: Search, title: "Search by meaning", body: "Describe a mood or a theme, not just a title." },
            { icon: Bot, title: "A grounded assistant", body: "Answers come only from catalog records and cite their books." },
            { icon: LineChart, title: "Reading insights", body: "Pages per day, monthly goals and your favourite genres." },
            { icon: Shield, title: "Private by default", body: "Scans, notes and conversations are yours alone. Photos expire automatically." },
          ].map((f, i) => (
            <Reveal key={f.title} delay={i * 0.06}>
              <TiltCard className="panel-lux h-full p-6">
                <f.icon className="h-6 w-6 text-cloth" aria-hidden />
                <h3 className="mt-4 text-lg">{f.title}</h3>
                <p className="mt-1.5 text-[15px] leading-relaxed text-charcoal-400">{f.body}</p>
              </TiltCard>
            </Reveal>
          ))}
        </div>
      </section>

      {/* CTA */}
      <section className="dark-surface relative overflow-hidden bg-ink-900 text-white">
        <Aurora intensity={0.7} />
        <div className="relative mx-auto flex max-w-6xl flex-col items-start gap-6 px-5 py-20 md:flex-row md:items-center md:justify-between">
          <Reveal>
            <h2 className="max-w-lg font-serif text-3xl text-white sm:text-4xl">Pick up the nearest book and try it.</h2>
            <p className="mt-2 text-ink-300">Free account. Your scans and notes stay private.</p>
          </Reveal>
          <div className="flex items-center gap-4">
            <ButtonLink href="/register" variant="brass" size="lg" className="shine">Create your account</ButtonLink>
            <Link href="/features" className="text-ink-300 underline-offset-4 hover:text-white hover:underline">All features</Link>
          </div>
        </div>
      </section>
    </>
  );
}
