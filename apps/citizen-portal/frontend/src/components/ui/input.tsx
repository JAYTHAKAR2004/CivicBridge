import * as React from "react";

import { cn } from "@/lib/utils";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        "flex h-10 w-full rounded-md border border-border-strong bg-white px-3 py-2 text-sm text-ink-primary placeholder:text-ink-muted/80 transition-colors focus:border-navy-900 focus:outline-none focus:ring-2 focus:ring-navy-900/15 disabled:cursor-not-allowed disabled:bg-sand-light disabled:text-ink-muted",
        className
      )}
      {...props}
    />
  )
);
Input.displayName = "Input";

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, ...props }, ref) => (
  <select
    ref={ref}
    className={cn(
      "flex h-10 w-full rounded-md border border-border-strong bg-white px-3 py-2 text-sm text-ink-primary transition-colors focus:border-navy-900 focus:outline-none focus:ring-2 focus:ring-navy-900/15 disabled:cursor-not-allowed disabled:bg-sand-light",
      className
    )}
    {...props}
  />
));
Select.displayName = "Select";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => (
  <textarea
    ref={ref}
    className={cn(
      "flex min-h-[88px] w-full rounded-md border border-border-strong bg-white px-3 py-2 text-sm text-ink-primary placeholder:text-ink-muted/80 transition-colors focus:border-navy-900 focus:outline-none focus:ring-2 focus:ring-navy-900/15 disabled:cursor-not-allowed disabled:bg-sand-light",
      className
    )}
    {...props}
  />
));
Textarea.displayName = "Textarea";

export function Label({ className, ...props }: React.LabelHTMLAttributes<HTMLLabelElement>) {
  return <label className={cn("text-sm font-medium text-navy-900", className)} {...props} />;
}
