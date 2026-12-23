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
    <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
      <div className="flex h-16 items-center border-b border-slate-200 px-5">
        <CivicBridgeLogo />
      </div>
      <nav aria-label="Primary" className="flex-1 space-y-1 p-3">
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
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-navy-900 text-white"
                  : "text-slate-700 hover:bg-slate-100 hover:text-slate-900"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
      <div className="border-t border-slate-200 p-4">
        <p className="text-[11px] leading-relaxed text-slate-500">
          Guidance only — not official approval. Verify all criteria on government portals.
        </p>
      </div>
    </aside>
  );
}
