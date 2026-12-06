import { BarChart3, BookMarked, Bot, Camera, FolderHeart, History, Search, Sparkles } from "lucide-react";
import { ButtonLink } from "@/components/ui/Button";

export const metadata = { title: "Features" };

const FEATURES = [
  { icon: Camera, title: "Camera and upload scanning", body: "Use your phone camera or upload JPEG, PNG or WebP photos. Results show confidence, evidence and alternatives." },
  { icon: History, title: "Scan history", body: "Reopen past results, rescan, confirm or correct them, and delete scans or their photos whenever you like." },
  { icon: BookMarked, title: "Personal library", body: "Track want to read, reading, finished and stopped. Log pages, rate, write notes and record dates." },
  { icon: FolderHeart, title: "Collections and favorites", body: "Group books however you think about them. Collections are private to you." },
  { icon: Sparkles, title: "Recommendations", body: "Content-based suggestions from day one, collaborative filtering once there's enough activity, and a reason for each pick." },
  { icon: Search, title: "Semantic search", body: "Search by meaning as well as by title, author or ISBN, with genre, language and year filters." },
  { icon: Bot, title: "Book assistant", body: "Ask questions about the catalog. Answers are grounded in the books' records and cite them." },
  { icon: BarChart3, title: "Reading insights", body: "Charts of your scans, pages read, favourite genres and monthly progress toward your goal." },
];

export default function Features() {
  return (
    <div className="mx-auto max-w-6xl px-5 py-16">
      <h1 className="max-w-2xl text-4xl">Everything that happens after you pick up a book</h1>
      <div className="mt-12 grid gap-x-10 gap-y-12 sm:grid-cols-2 lg:grid-cols-4">
        {FEATURES.map(({ icon: Icon, title, body }) => (
          <div key={title}>
            <Icon className="h-6 w-6 text-cloth" aria-hidden />
            <h2 className="mt-3 text-lg">{title}</h2>
            <p className="mt-1.5 text-[15px] leading-relaxed text-charcoal-400">{body}</p>
          </div>
        ))}
      </div>
      <ButtonLink href="/register" className="mt-14">
        Create an account
      </ButtonLink>
    </div>
  );
}
