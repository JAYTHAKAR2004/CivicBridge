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
      className={cn("inline-flex items-center gap-2.5 focus-visible:outline-2 focus-visible:outline-teal-600 rounded-md", className)}
    >
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-navy-900 text-white shadow-xs">
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" aria-hidden="true">
          <path
            d="M4 16V12a8 8 0 0 1 16 0v4"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <path
            d="M7.5 16v-3a4.5 4.5 0 0 1 9 0v3"
            stroke="#2dd4bf"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <path d="M3 16h18" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
      </span>
      {compact ? null : (
        <span className="flex flex-col leading-none">
          <span className="text-base font-bold tracking-tight text-navy-900">CivicBridge</span>
          <span className="text-[11px] font-medium text-slate-500">Gujarat Scholarships</span>
        </span>
      )}
    </Link>
  );
}
