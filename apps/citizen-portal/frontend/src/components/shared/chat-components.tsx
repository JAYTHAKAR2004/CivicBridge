"use client";

import Link from "next/link";
import { AlertCircle, CheckCircle2, FileText, SendHorizontal, ShieldCheck } from "lucide-react";

import { EligibilityBadge } from "@/components/shared/eligibility-badge";
import { SourceReference } from "@/components/shared/source-reference";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { AssistantEligibilityResult, ChatMessageItem } from "@/types";

function StructuredEligibilityCard({ result }: { result: AssistantEligibilityResult }) {
  return (
    <div
      className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700"
      data-testid={`c1-eligibility-${result.scholarship_id}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-semibold text-navy-950">
          <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-teal-700" aria-hidden="true" />
          <span>{result.scholarship_id}</span>
        </div>
        {/* Strictly derived from deterministic C1 `eligibility_status` — never from prose. */}
        <EligibilityBadge status={result.eligibility_status} />
      </div>

      <p className="mt-1.5 text-[11px] font-medium text-slate-500">
        Deterministic rule evaluation · Guidance only (not official approval)
      </p>

      <div className="mt-2 flex flex-wrap gap-2 text-[11px]">
        <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-emerald-800">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          Satisfied: {result.satisfied_criteria.length}
        </span>
        <span className="inline-flex items-center gap-1 rounded-md bg-red-50 px-2 py-0.5 font-medium text-red-800">
          <AlertCircle className="h-3 w-3" aria-hidden="true" />
          Unmet: {result.unmet_criteria.length}
        </span>
        <span className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-2 py-0.5 font-medium text-amber-800">
          Missing info: {result.missing_information.length}
        </span>
      </div>

      {result.unmet_criteria.length > 0 ? (
        <ul className="mt-2 list-disc space-y-0.5 pl-4 text-[11px] text-red-900">
          {result.unmet_criteria.slice(0, 3).map((crit) => (
            <li key={crit.rule_code}>{crit.description}</li>
          ))}
        </ul>
      ) : null}

      {result.missing_information.length > 0 ? (
        <p className="mt-2 text-[11px] text-amber-900">
          Needed to evaluate further:{" "}
          {result.missing_information
            .slice(0, 4)
            .map((crit) => crit.description)
            .join("; ")}
        </p>
      ) : null}

      {result.warnings.length > 0 ? (
        <p className="mt-1.5 text-[11px] text-slate-600">{result.warnings.join(" ")}</p>
      ) : null}
    </div>
  );
}

export function ChatMessage({ message }: { message: ChatMessageItem }) {
  const isUser = message.role === "user";
  const hasEligibilityResults = Boolean(message.eligibilityResults?.length);
  const hasScholarships = Boolean(message.relevantScholarships?.length);
  const hasDocuments = Boolean(message.documentGuidance?.length);

  return (
    <div className={cn("flex w-full", isUser ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[90%] rounded-2xl px-4 py-3 text-sm leading-relaxed sm:max-w-[80%]",
          isUser
            ? "bg-navy-900 text-white"
            : message.status === "unavailable" || message.status === "error"
              ? "border border-amber-200 bg-amber-50 text-amber-950"
              : "border border-slate-200 bg-white text-slate-800"
        )}
      >
        {!isUser && hasEligibilityResults ? (
          <section
            aria-label="Deterministic C1 eligibility results"
            className="mb-3 space-y-2 border-b border-slate-100 pb-3"
          >
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="teal">Verified C1 Status</Badge>
              <span className="text-[11px] text-slate-500">
                Computed by deterministic rules — independent of explanation text
              </span>
            </div>
            {message.eligibilityResults!.map((result) => (
              <StructuredEligibilityCard key={result.scholarship_id} result={result} />
            ))}
          </section>
        ) : null}

        {!isUser && message.translationFallback ? (
          <p className="mb-2 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] text-amber-900">
            Showing verified English guidance fallback where localized text is not yet verified.
          </p>
        ) : null}

        <div className={cn(!isUser && hasEligibilityResults && "text-slate-700")}>
          {!isUser && hasEligibilityResults ? (
            <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              {message.llmUsed ? "Generated explanation" : "Grounded summary"}
            </p>
          ) : null}
          <p className="whitespace-pre-wrap">{message.content}</p>
        </div>

        {!isUser && hasScholarships ? (
          <div className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-100 pt-2.5">
            {message.relevantScholarships!.slice(0, 4).map((scheme) => (
              <Link
                key={scheme.scheme_code}
                href={`/scholarships/${encodeURIComponent(scheme.scheme_code)}`}
                className="inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium text-navy-900 transition-colors hover:border-teal-600 hover:bg-teal-50"
              >
                {scheme.scheme_code}: {scheme.name}
              </Link>
            ))}
          </div>
        ) : null}

        {!isUser && hasDocuments ? (
          <div className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5">
            {message.documentGuidance!.map((docGroup) => (
              <div
                key={docGroup.scholarship_id}
                className="flex flex-wrap items-center gap-2 rounded-lg bg-slate-50 px-2.5 py-1.5 text-[11px] text-slate-700"
              >
                <FileText className="h-3.5 w-3.5 shrink-0 text-teal-700" aria-hidden="true" />
                <span className="font-medium text-navy-950">{docGroup.scheme_name}</span>
                <span>
                  {docGroup.mandatory_count} mandatory · {docGroup.optional_count} optional
                </span>
              </div>
            ))}
          </div>
        ) : null}

        {message.sources?.length ? (
          <div className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5">
            {message.sources.map((src) => (
              <SourceReference
                key={src.url}
                label={src.label}
                url={src.url}
                lastVerifiedAt={src.verifiedAt}
              />
            ))}
          </div>
        ) : null}

        {!isUser && message.llmStatus ? (
          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2 text-[10px] text-slate-500">
            <span>
              {message.llmUsed
                ? `Explanation status: ${message.llmStatus}`
                : "Deterministic grounded response (LLM disabled or fallback)"}
            </span>
            {message.detectedIntent ? <span>Intent: {message.detectedIntent}</span> : null}
          </div>
        ) : null}
      </div>
    </div>
  );
}

export function ChatInput({
  value,
  onChange,
  onSend,
  disabled = false,
  placeholder = "Ask about UG/PG scholarships, eligibility, or documents...",
}: {
  value: string;
  onChange: (next: string) => void;
  onSend: () => void;
  disabled?: boolean;
  placeholder?: string;
}) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (value.trim() && !disabled) onSend();
      }}
      className="flex items-end gap-2 rounded-xl border border-slate-300 bg-white p-2 focus-within:border-teal-600 focus-within:ring-2 focus-within:ring-teal-600/20"
    >
      <Textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        disabled={disabled}
        rows={2}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            if (value.trim() && !disabled) onSend();
          }
        }}
        className="min-h-[48px] resize-none border-0 p-2 shadow-none focus:ring-0"
        aria-label="Message CivicBridge assistant"
      />
      <Button
        type="submit"
        variant="accent"
        disabled={disabled || !value.trim()}
        aria-label="Send message"
        className="shrink-0"
      >
        <SendHorizontal className="h-4 w-4" aria-hidden="true" />
        Send
      </Button>
    </form>
  );
}
