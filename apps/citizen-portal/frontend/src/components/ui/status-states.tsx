"use client";

import type { ReactNode } from "react";
import { AlertCircle, AlertTriangle, Info, ShieldAlert } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useLanguage } from "@/lib/i18n/language-provider";
import { cn } from "@/lib/utils";

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center",
        className
      )}
    >
      {icon ? (
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-slate-100 text-slate-600">
          {icon}
        </div>
      ) : null}
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-slate-600">{description}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}

export function LoadingSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3" aria-busy="true" aria-label="Loading content">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="h-4 w-2/5 animate-pulse rounded bg-slate-200" />
          <div className="mt-3 h-3 w-4/5 animate-pulse rounded bg-slate-100" />
          <div className="mt-2 h-3 w-3/5 animate-pulse rounded bg-slate-100" />
        </div>
      ))}
    </div>
  );
}

export function ErrorState({
  title = "Something went wrong",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  const { t } = useLanguage();
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-xl border border-red-200 bg-red-50 p-5 text-red-900 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-700" />
        <div>
          <p className="text-sm font-semibold">{title}</p>
          <p className="mt-0.5 text-sm text-red-800">{message}</p>
        </div>
      </div>
      {onRetry ? (
        <Button variant="outline" size="sm" onClick={onRetry} className="shrink-0 border-red-300 bg-white text-red-900 hover:bg-red-100">
          {t.common.retry}
        </Button>
      ) : null}
    </div>
  );
}

export function ServiceNotConnectedNotice({
  endpoint,
  phase,
  detail,
}: {
  endpoint: string;
  phase: string;
  detail: string;
}) {
  const { t } = useLanguage();
  return (
    <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-slate-800">
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-navy-700" />
      <div className="text-xs leading-relaxed">
        <p className="font-semibold text-slate-900">
          {t.common.apiUnavailableTitle} ({phase})
        </p>
        <p className="mt-0.5 text-slate-600">
          {detail} Target interface: <code className="rounded bg-slate-200/70 px-1 py-0.5 text-[11px]">{endpoint}</code>.
        </p>
      </div>
    </div>
  );
}

export function DisclaimerBanner({ className }: { className?: string }) {
  const { t } = useLanguage();
  return (
    <div
      role="note"
      className={cn(
        "flex items-start gap-3 rounded-xl border border-navy-900/15 bg-navy-900/[0.03] px-4 py-3 text-slate-800",
        className
      )}
    >
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-navy-800" />
      <p className="text-xs leading-relaxed">
        <span className="font-semibold text-navy-900">{t.common.disclaimerTitle}:</span>{" "}
        {t.common.disclaimerBody}
      </p>
    </div>
  );
}

export function PreviewModeBanner({ className }: { className?: string }) {
  const { t } = useLanguage();
  return (
    <div
      role="note"
      className={cn(
        "flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-amber-950",
        className
      )}
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
      <p className="text-xs leading-relaxed">{t.common.demoNotice}</p>
    </div>
  );
}
