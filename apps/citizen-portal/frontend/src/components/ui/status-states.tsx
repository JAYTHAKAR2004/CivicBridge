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
        "flex flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-white px-6 py-12 text-center",
        className
      )}
    >
      {icon ? (
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-md bg-sand-light text-navy-900">
          {icon}
        </div>
      ) : null}
      <h3 className="text-base font-bold text-navy-900">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm leading-relaxed text-ink-secondary">{description}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}

export function LoadingSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3" aria-busy="true" aria-label="Loading content">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="rounded-lg border border-border-subtle bg-white p-5">
          <div className="h-4 w-2/5 animate-pulse rounded bg-sand" />
          <div className="mt-3 h-3 w-4/5 animate-pulse rounded bg-sand-light" />
          <div className="mt-2 h-3 w-3/5 animate-pulse rounded bg-sand-light" />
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
      className="flex flex-col gap-3 rounded-lg border border-red-200 bg-red-50/90 p-5 text-red-900 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-700" />
        <div>
          <p className="text-sm font-semibold">{title}</p>
          <p className="mt-0.5 text-sm text-red-800">{message}</p>
        </div>
      </div>
      {onRetry ? (
        <Button
          variant="outline"
          size="sm"
          onClick={onRetry}
          className="shrink-0 border-red-300 bg-white text-red-900 hover:bg-red-100"
        >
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
    <div className="flex items-start gap-3 rounded-lg border border-border-subtle bg-sand-light/70 p-4 text-ink-primary">
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-navy-900" />
      <div className="text-xs leading-relaxed">
        <p className="font-semibold text-navy-900">
          {t.common.apiUnavailableTitle} ({phase})
        </p>
        <p className="mt-0.5 text-ink-secondary">
          {detail} Target interface:{" "}
          <code className="rounded bg-sand px-1.5 py-0.5 text-[11px] text-navy-900">{endpoint}</code>.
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
        "flex items-start gap-3 rounded-lg border border-sand-border border-l-4 border-l-navy-900 bg-white px-4 py-3 text-ink-primary",
        className
      )}
    >
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-navy-900" />
      <p className="text-xs leading-relaxed text-ink-secondary">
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
        "flex items-start gap-3 rounded-lg border border-terracotta-200 border-l-4 border-l-terracotta-600 bg-terracotta-50 px-4 py-3 text-ink-primary",
        className
      )}
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-terracotta-700" />
      <p className="text-xs leading-relaxed text-ink-secondary">{t.common.demoNotice}</p>
    </div>
  );
}
