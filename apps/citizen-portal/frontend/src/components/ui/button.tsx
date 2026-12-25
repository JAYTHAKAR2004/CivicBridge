import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-semibold transition-all duration-150 active:scale-[0.99] disabled:pointer-events-none disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700",
  {
    variants: {
      variant: {
        primary: "bg-navy-900 text-white hover:bg-navy-800 shadow-[0_1px_2px_rgba(24,43,73,0.18)]",
        accent: "bg-teal-700 text-white hover:bg-teal-600 shadow-[0_1px_2px_rgba(40,91,75,0.18)]",
        terracotta:
          "bg-terracotta-600 text-white hover:bg-terracotta-700 shadow-[0_1px_2px_rgba(198,107,78,0.2)]",
        outline:
          "border border-border-strong bg-white text-navy-900 hover:bg-ivory hover:border-navy-900/40",
        ghost: "text-ink-secondary hover:bg-sand-light hover:text-navy-900",
        danger: "bg-red-700 text-white hover:bg-red-800 shadow-xs",
      },
      size: {
        sm: "h-9 px-3 text-xs",
        md: "h-10 px-4",
        lg: "h-11 px-6 text-base",
        icon: "h-9 w-9",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "md",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, type = "button", ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  )
);
Button.displayName = "Button";

export { buttonVariants };
