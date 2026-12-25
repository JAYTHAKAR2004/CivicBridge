"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bookmark,
  FileText,
  LayoutDashboard,
  MessageSquare,
  Search,
  Settings,
  UserCircle,
} from "lucide-react";

import { CivicBridgeLogo } from "@/components/ui/civic-logo";
import { useLanguage } from "@/lib/i18n/language-provider";
import { cn } from "@/lib/utils";

export function useNavItems() {
  const { t } = useLanguage();
  return [
    { href: "/dashboard", label: t.nav.dashboard, icon: LayoutDashboard },
    { href: "/scholarships", label: t.nav.scholarships, icon: Search },
    { href: "/assistant", label: t.nav.assistant, icon: MessageSquare },
    { href: "/saved", label: t.nav.saved, icon: Bookmark },
    { href: "/documents", label: t.nav.documents, icon: FileText },
    { href: "/profile", label: t.nav.profile, icon: UserCircle },
    { href: "/settings", label: t.nav.settings, icon: Settings },
  ];
}

export function AppSidebar() {
  const pathname = usePathname();
  const navItems = useNavItems();

  return (
    <aside className="hidden w-64 shrink-0 border-r border-border-subtle bg-white lg:flex lg:flex-col">
      <div className="flex h-16 items-center border-b border-border-subtle px-5">
        <CivicBridgeLogo />
      </div>
      <nav aria-label="Primary" className="flex-1 space-y-1 px-3 py-4">
        <p className="px-3 pb-2 text-[10px] font-bold uppercase tracking-[0.14em] text-ink-muted">
          Student Workspace
        </p>
        {navItems.map((item) => {
          const active =
            pathname === item.href ||
            (item.href !== "/" && pathname.startsWith(`${item.href}/`));
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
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
      <div className="border-t border-border-subtle bg-ivory/70 p-4">
        <p className="text-[11px] leading-relaxed text-ink-muted">
          Guidance only — not official approval. Verify all criteria on government portals.
        </p>
      </div>
    </aside>
  );
}
