import { ButtonLink } from "@/components/ui/Button";

export const metadata = { title: "How it works" };

const STEPS = [
  ["Check the photo", "The image is decoded and checked: real format, size limits, minimum resolution. Location data and other metadata are stripped when it's stored."],
  ["Find the cover", "Colour edge detection looks for the book's outline and straightens it, so a tilted photo reads like a flat scan. Contrast is balanced and noise reduced."],
  ["Compare with the catalog", "A compact visual fingerprint narrows the field, then keypoint matching checks whether the photo and a catalog cover line up under one perspective transform. Real matches produce many consistent keypoints; lookalikes don't."],
  ["Read the text", "OCR reads the title, author and any ISBN. ISBNs are only trusted when their checksum is valid. If the ISBN isn't in the catalog yet, Open Library and Google Books are asked."],
  ["Weigh the evidence", "Each signal becomes a probability and they're combined. Above 75% you get a confident match; between 45% and 75% a possible match with alternatives; below that, an honest 'not sure'."],
  ["You decide", "Confirm the match, pick a different one, or reject it. Corrections are recorded and used to measure how often the top guess is right."],
];

export default function HowItWorks() {
  return (
    <div className="mx-auto max-w-3xl px-5 py-16">
      <h1 className="text-4xl">How recognition works</h1>
      <p className="mt-4 text-lg leading-relaxed text-charcoal-400">
        ShelfScanner doesn&apos;t ask one model for an answer and hope. It collects separate kinds of evidence and shows you each one.
      </p>
      <ol className="mt-12 space-y-10">
        {STEPS.map(([title, body], i) => (
          <li key={title} className="grid grid-cols-[2.5rem_1fr] gap-4">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-ink font-serif text-white">{i + 1}</span>
            <div>
              <h2 className="text-xl">{title}</h2>
              <p className="mt-1.5 leading-relaxed text-charcoal-400">{body}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="mt-14 rounded-xl border border-paper-200 bg-white p-6">
        <h2 className="text-xl">What we&apos;ve measured, and what we haven&apos;t</h2>
        <p className="mt-2 leading-relaxed text-charcoal-400">
          The pipeline is evaluated on simulated phone photos of the catalog&apos;s covers. Those numbers are published with the project&apos;s
          model evaluation notes and say nothing about accuracy on every real-world photo. In the app, the admin dashboard tracks how often users
          confirm the top guess.
        </p>
      </div>
      <ButtonLink href="/register" className="mt-10">
        Try it with a book
      </ButtonLink>
    </div>
  );
}
