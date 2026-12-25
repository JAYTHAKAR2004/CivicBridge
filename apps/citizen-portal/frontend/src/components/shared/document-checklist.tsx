"use client";

import { CheckSquare, ExternalLink, Square } from "lucide-react";

import { SourceReference } from "@/components/shared/source-reference";
import { Badge } from "@/components/ui/badge";
import { isSafeHttpsUrl } from "@/lib/utils";
import type { DocumentItem } from "@/types";

export function DocumentChecklist({
  items,
  checkedCodes,
  onToggle,
}: {
  items: DocumentItem[];
  checkedCodes: Set<string>;
  onToggle?: (code: string) => void;
}) {
  return (
    <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
      {items.map((doc) => {
        const checked = checkedCodes.has(doc.document_code);
        const descriptionText = doc.purpose || doc.description;
        return (
          <li key={doc.document_code} className="flex items-start gap-3 p-4">
            <button
              type="button"
              onClick={() => onToggle?.(doc.document_code)}
              aria-pressed={checked}
              aria-label={`Mark ${doc.document_name} as ${checked ? "incomplete" : "ready"}`}
              className="-m-1.5 inline-flex min-h-9 min-w-9 shrink-0 items-center justify-center rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-teal-700"
            >
              {checked ? (
                <CheckSquare className="h-5 w-5 text-teal-700" />
              ) : (
                <Square className="h-5 w-5" />
              )}
            </button>
            <div className="min-w-0 flex-1 space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={
                    checked
                      ? "text-sm font-medium text-slate-500 line-through"
                      : "text-sm font-medium text-slate-900"
                  }
                >
                  {doc.document_name}
                </span>
                <Badge variant={doc.is_mandatory ? "navy" : "neutral"}>
                  {doc.is_mandatory ? "Mandatory" : "Conditional"}
                </Badge>
              </div>
              {descriptionText ? <p className="text-xs text-slate-600">{descriptionText}</p> : null}
              {doc.condition_note ? (
                <p className="text-xs text-amber-800">{doc.condition_note}</p>
              ) : null}
              {doc.issuing_authority ? (
                <p className="text-xs text-slate-600">
                  Issuing authority: {doc.issuing_authority}
                </p>
              ) : null}
              {doc.accepted_formats?.length ? (
                <p className="text-xs text-slate-600">
                  Accepted formats: {doc.accepted_formats.join(", ")}
                </p>
              ) : null}
              {doc.instructions ? (
                <p className="text-xs text-slate-600">{doc.instructions}</p>
              ) : null}
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-0.5">
                {isSafeHttpsUrl(doc.official_instruction_ref) ? (
                  <a
                    href={doc.official_instruction_ref}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:text-teal-800"
                  >
                    Official instructions
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </a>
                ) : null}
                {doc.source_reference ? (
                  <SourceReference
                    label="Official source"
                    url={doc.source_reference}
                    lastVerifiedAt={doc.last_verified_at}
                  />
                ) : null}
              </div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
