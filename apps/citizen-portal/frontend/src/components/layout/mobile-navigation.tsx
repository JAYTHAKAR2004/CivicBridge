"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect } from "react";
import { X } from "lucide-react";

import { useNavItems } from "@/components/layout/app-sidebar";
import { Button } from "@/components/ui/button";
import { CivicBridgeLogo } from "@/components/ui/civic-logo";
import { useLanguage } from "@/lib/i18n/language-provider";
import { cn } from "@/lib/utils";

export function MobileNavigation({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const pathname = usePathname();
  const navItems = useNavItems();
  const { t } = useLanguage();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true" aria-label="Mobile navigation">
      <div className="fixed inset-0 bg-navy-950/45" onClick={onClose} aria-hidden="true" />
      <div className="relative flex w-72 max-w-[85vw] flex-col bg-white shadow-xl">
        <div className="flex h-16 items-center justify-between border-b border-border-subtle px-4">
          <CivicBridgeLogo />
          <Button variant="ghost" size="icon" onClick={onClose} aria-label={t.nav.closeMenu}>
            <X className="h-5 w-5" />
          </Button>
        </div>
        <nav aria-label="Mobile primary" className="flex-1 space-y-1 p-3">
          {navItems.map((item) => {
            const active =
              pathname === item.href ||
              (item.href !== "/" && pathname.startsWith(`${item.href}/`));
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium transition-colors",
                  active
                    ? "border-l-2 border-terracotta-600 bg-ivory font-semibold text-navy-900"
                    : "text-ink-secondary hover:bg-sand-light/70 hover:text-navy-900"
                )}
              >
                <Icon
                  className={cn("h-4 w-4 shrink-0", active ? "text-terracotta-700" : "text-ink-muted")}
                  aria-hidden="true"
                />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
