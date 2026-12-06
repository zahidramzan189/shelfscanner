import { Check, Circle } from "lucide-react";
import clsx from "clsx";
import { passwordChecks, passwordScore } from "@/lib/format";

const LABELS = ["Too weak", "Weak", "Fair", "Good", "Strong"];
const COLORS = ["bg-danger", "bg-danger", "bg-brass", "bg-cloth", "bg-cloth"];

export function PasswordStrength({ password, username, email }: { password: string; username?: string; email?: string }) {
  const score = passwordScore(password);
  const checks = passwordChecks(password, username, email);
  if (!password) return null;
  return (
    <div className="space-y-2" aria-live="polite">
      <div className="flex items-center gap-3">
        <div className="flex flex-1 gap-1" aria-hidden>
          {[0, 1, 2, 3].map((i) => (
            <span key={i} className={clsx("h-1.5 flex-1 rounded-full", i < Math.max(score, 1) ? COLORS[score] : "bg-paper-200")} />
          ))}
        </div>
        <span className="w-16 text-right text-xs font-medium text-charcoal-400">{LABELS[score]}</span>
      </div>
      <ul className="space-y-0.5 text-xs">
        {checks.map((c) => (
          <li key={c.label} className={clsx("flex items-center gap-1.5", c.ok ? "text-cloth" : "text-charcoal-400")}>
            {c.ok ? <Check className="h-3.5 w-3.5" aria-hidden /> : <Circle className="h-3 w-3" aria-hidden />}
            {c.label}
            <span className="sr-only">{c.ok ? "(met)" : "(not met)"}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
