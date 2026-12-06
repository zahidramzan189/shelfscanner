import Link from "next/link";
import clsx from "clsx";

export function Logo({ dark, href = "/" }: { dark?: boolean; href?: string }) {
  return (
    <Link href={href} className={clsx("inline-flex items-center gap-2.5 font-serif text-[19px]", dark ? "text-white" : "text-ink")}>
      <svg viewBox="0 0 32 32" className="h-7 w-7" aria-hidden>
        <rect width="32" height="32" rx="7" fill={dark ? "#F5F6F3" : "#14213D"} />
        <rect x="8" y="7" width="5" height="18" rx="1" fill={dark ? "#14213D" : "#F5F6F3"} />
        <rect x="14.5" y="9" width="4" height="16" rx="1" fill="#1F6F5C" />
        <rect x="20" y="6" width="4.5" height="19" rx="1" transform="rotate(8 22 15)" fill="#D4A63A" />
        <rect x="5" y="25" width="22" height="2" rx="1" fill={dark ? "#14213D" : "#F5F6F3"} />
      </svg>
      ShelfScanner
    </Link>
  );
}
