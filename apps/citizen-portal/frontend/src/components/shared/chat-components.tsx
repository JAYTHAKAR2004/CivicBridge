"use client";

import { SendHorizontal } from "lucide-react";

import { SourceReference } from "@/components/shared/source-reference";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { ChatMessageItem } from "@/types";

export function ChatMessage({ message }: { message: ChatMessageItem }) {
  const isUser = message.role === "user";

  return (
    <div className={cn("flex w-full", isUser ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed sm:max-w-[75%]",
          isUser
            ? "bg-navy-900 text-white"
            : message.status === "unavailable" || message.status === "error"
              ? "border border-amber-200 bg-amber-50 text-amber-950"
              : "border border-slate-200 bg-white text-slate-800"
        )}
      >
        <p className="whitespace-pre-wrap">{message.content}</p>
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
