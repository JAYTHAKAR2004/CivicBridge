import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-sm border px-2.5 py-0.5 text-xs font-medium tracking-tight",
  {
    variants: {
      variant: {
        neutral: "border-sand-border bg-sand-light text-ink-secondary",
        navy: "border-navy-200 bg-navy-100/70 text-navy-900",
        teal: "border-teal-200 bg-teal-50 text-teal-800",
        terracotta: "border-terracotta-200 bg-terracotta-50 text-terracotta-700",
        success: "border-teal-200 bg-teal-50 text-teal-800",
        warning: "border-amber-200 bg-amber-50 text-amber-900",
        danger: "border-red-200 bg-red-50 text-red-800",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
