import type { Metadata } from "next";
import { Inter, Noto_Sans_Devanagari, Noto_Sans_Gujarati } from "next/font/google";
import type { ReactNode } from "react";

import { AppProviders } from "@/components/providers/app-providers";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const notoGujarati = Noto_Sans_Gujarati({
  subsets: ["gujarati"],
  variable: "--font-noto-gu",
  weight: ["400", "500", "600", "700"],
  display: "swap",
});

const notoDevanagari = Noto_Sans_Devanagari({
  subsets: ["devanagari"],
  variable: "--font-noto-hi",
  weight: ["400", "500", "600", "700"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "CivicBridge — Scholarship Guidance for Gujarat Students",
  description:
    "Discover Gujarat state and selected central government scholarships, understand deterministic eligibility guidance, prepare scheme-specific documents, and navigate official portals.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${notoGujarati.variable} ${notoDevanagari.variable}`}
    >
      <body className="min-h-screen bg-surface-canvas text-ink-primary">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
