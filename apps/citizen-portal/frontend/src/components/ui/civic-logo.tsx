import Link from "next/link";

import { cn } from "@/lib/utils";

export function CivicBridgeLogo({
  href = "/",
  compact = false,
  className,
}: {
  href?: string;
  compact?: boolean;
  className?: string;
}) {
  return (
    <Link
      href={href}
      aria-label={compact ? "CivicBridge home" : undefined}
      className={cn(
        "inline-flex items-center gap-2.5 rounded-md focus-visible:outline-2 focus-visible:outline-teal-700",
        className
      )}
    >
      {/* Graduation cap over civic bridge mark matching the CivicBridge banner identity */}
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-navy-900 shadow-[0_1px_2px_rgba(24,43,73,0.2)]">
        <svg viewBox="0 0 32 32" className="h-6 w-6" fill="none" aria-hidden="true">
          {/* Graduation cap */}
          <path d="M16 5L4 10.5L16 16L28 10.5L16 5Z" fill="#F7F5EF" />
          {/* Tassel */}
          <path d="M6.5 11.7V17" stroke="#C66B4E" strokeWidth="1.6" strokeLinecap="round" />
          <circle cx="6.5" cy="17.8" r="1.2" fill="#C66B4E" />
          {/* Bridge arch under cap */}
          <path
            d="M8.5 22.5C10.5 18.2 13 16.8 16 16.8C19 16.8 21.5 18.2 23.5 22.5"
            stroke="#93C5FD"
            strokeWidth="2"
            strokeLinecap="round"
          />
          {/* Bridge pillars */}
          <path d="M13 22.5V19.3M16 22.5V18.5M19 22.5V19.3" stroke="#93C5FD" strokeWidth="1.5" strokeLinecap="round" />
          {/* Sweeping bridge deck wave */}
          <path
            d="M5 24.8C11.5 22.2 20.5 22.2 27 25.2"
            stroke="#C66B4E"
            strokeWidth="2"
            strokeLinecap="round"
          />
        </svg>
      </span>
      {compact ? null : (
        <span className="flex flex-col leading-none">
          <span className="font-[family-name:var(--font-display)] text-base font-bold tracking-tight text-navy-900">
            CivicBridge
          </span>
          <span className="mt-0.5 hidden text-[10.5px] font-medium tracking-wide text-ink-muted sm:inline">
            Bridging Students to Opportunities
          </span>
        </span>
      )}
    </Link>
  );
}
