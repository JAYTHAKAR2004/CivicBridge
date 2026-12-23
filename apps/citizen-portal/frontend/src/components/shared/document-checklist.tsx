"use client";

import { CheckSquare, ExternalLink, Square } from "lucide-react";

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
        return (
          <li key={doc.document_code} className="flex items-start gap-3 p-4">
            <button
              type="button"
              onClick={() => onToggle?.(doc.document_code)}
              aria-pressed={checked}
              aria-label={`Mark ${doc.document_name} as ${checked ? "incomplete" : "ready"}`}
              className="mt-0.5 shrink-0 text-slate-500 hover:text-teal-700"
            >
              {checked ? (
                <CheckSquare className="h-5 w-5 text-teal-700" />
              ) : (
                <Square className="h-5 w-5" />
              )}
            </button>
            <div className="min-w-0 flex-1 space-y-1">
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
              {doc.purpose ? <p className="text-xs text-slate-600">{doc.purpose}</p> : null}
              {doc.condition_note ? (
                <p className="text-xs text-amber-800">{doc.condition_note}</p>
              ) : null}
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
            </div>
          </li>
        );
      })}
    </ul>
  );
}
