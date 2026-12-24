"use client";

import Link from "next/link";
import {
  ArrowRight,
  Award,
  CheckCircle2,
  ClipboardCheck,
  ExternalLink,
  FileSearch,
  Globe,
  HandCoins,
  Layers,
  Lock,
  Scale,
  ShieldCheck,
  Users,
} from "lucide-react";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { CivicBridgeLogo } from "@/components/ui/civic-logo";
import { Card, CardContent } from "@/components/ui/card";
import { DisclaimerBanner } from "@/components/ui/status-states";
import { useLanguage } from "@/lib/i18n/language-provider";

const FAQS = [
  {
    q: "Does CivicBridge approve or submit scholarship applications?",
    a: "No. CivicBridge provides guidance, eligibility explanations, and document checklists based on recorded official criteria. You always submit applications directly on the official government portal, and only the issuing authority determines approval.",
  },
  {
    q: "How are eligibility results determined?",
    a: "Eligibility outcomes are evaluated exclusively by a deterministic Python rule engine on the Scholarship Services backend—never guessed by an AI model or computed in browser JavaScript. Every result is one of three statuses: Potentially eligible, Not eligible based on known criteria, or Insufficient information.",
  },
  {
    q: "Do I have to create an account to explore scholarships?",
    a: "No. Discovery, eligibility guidance, and document instructions are designed to be guest-first. An optional account is only for saving scholarship snapshots, tracking checklists across devices, and managing consent history.",
  },
  {
    q: "What personal information do you avoid collecting?",
    a: "CivicBridge follows progressive data minimization. It never requests Aadhaar numbers, PAN cards, bank account numbers, IFSC codes, or uploaded certificate scans.",
  },
  {
    q: "Are Gujarat state and central schemes covered?",
    a: "The platform is scoped to undergraduate (UG) and postgraduate (PG) students studying in Gujarat, covering curated Gujarat state schemes and selected central government schemes available to eligible Gujarat students. Coverage is not claimed to be exhaustive.",
  },
];

export default function LandingPage() {
  const { t } = useLanguage();

  const categories = [
    { key: "merit" as const, icon: Award, desc: "Academic performance scholarships for UG and PG courses." },
    { key: "means" as const, icon: HandCoins, desc: "Income-threshold support evaluated with transparent intervals." },
    { key: "category_specific" as const, icon: Users, desc: "Schemes for specific reservation categories where officially applicable." },
    { key: "disability" as const, icon: ShieldCheck, desc: "Accessibility and disability-related scholarship support." },
    { key: "gender_specific" as const, icon: Layers, desc: "Programs specifically established to support women students." },
    { key: "special" as const, icon: FileSearch, desc: "Targeted central and state programs with special conditions." },
  ];

  const steps = [
    {
      num: "01",
      title: "Share minimal education details",
      desc: "Start with study state, level (UG/PG), and course. Sensitive attributes are requested only when a scheme requires them.",
    },
    {
      num: "02",
      title: "Discover grounded schemes",
      desc: "Search across curated Gujarat state and selected central scholarships with official source links and verification dates.",
    },
    {
      num: "03",
      title: "Review deterministic eligibility",
      desc: "See satisfied, unmet, and missing conditions produced by the backend rule engine—never guessed by an LLM.",
    },
    {
      num: "04",
      title: "Prepare documents & apply officially",
      desc: "Follow scheme-specific checklists and navigate straight to the official government portal to submit your application.",
    },
  ];

  const features = [
    {
      icon: Scale,
      title: "Deterministic eligibility engine",
      desc: "Clear rule-group outcomes (ALL_OF / ANY_OF) with transparent handling of overlapping income bands.",
    },
    {
      icon: ClipboardCheck,
      title: "Scheme-specific checklists",
      desc: "Mandatory vs. conditional document requirements linked to official instruction references.",
    },
    {
      icon: Globe,
      title: "English, Gujarati & Hindi",
      desc: "Structured multilingual interface with Unicode NFC normalization planned for Indic search.",
    },
    {
      icon: Lock,
      title: "Consent-first architecture",
      desc: "Explicit, revocable consent before sharing minimized attributes across independent agent networks.",
    },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-white">
      {/* Navigation */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-xs">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
          <CivicBridgeLogo className="shrink-0" />
          <nav
            aria-label="Landing navigation"
            className="hidden items-center gap-6 text-sm font-medium text-slate-700 lg:flex"
          >
            <a href="#categories" className="whitespace-nowrap hover:text-navy-900">Categories</a>
            <a href="#how-it-works" className="whitespace-nowrap hover:text-navy-900">{t.common.howItWorks}</a>
            <a href="#trust" className="whitespace-nowrap hover:text-navy-900">Privacy</a>
            <a href="#faq" className="whitespace-nowrap hover:text-navy-900">FAQ</a>
            <Link href="/dashboard" className="whitespace-nowrap hover:text-navy-900">{t.nav.dashboard}</Link>
          </nav>
          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            <LanguageSwitcher compact />
            <Link
              href="/login"
              className="inline-flex min-h-9 items-center whitespace-nowrap rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50 sm:text-sm"
            >
              {t.common.signIn}
            </Link>
            <Link
              href="/register"
              className="hidden min-h-9 items-center whitespace-nowrap rounded-lg bg-navy-900 px-3.5 py-1.5 text-sm font-medium text-white hover:bg-navy-800 sm:inline-flex"
            >
              {t.common.createAccount}
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="border-b border-slate-200 bg-surface-canvas">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:items-center lg:py-24">
            <div className="space-y-6 lg:col-span-7">
              <p className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
                {t.landing.eyebrow}
              </p>
              <h1 className="text-3xl font-bold tracking-tight text-navy-950 sm:text-5xl sm:leading-[1.12]">
                {t.landing.heroTitle}
              </h1>
              <p className="max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
                {t.landing.heroSubtitle}
              </p>
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  href="/scholarships"
                  className="inline-flex items-center gap-2 rounded-lg bg-navy-900 px-5 py-3 text-sm font-semibold text-white hover:bg-navy-800"
                >
                  {t.common.exploreScholarships}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <a
                  href="#how-it-works"
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-800 hover:bg-slate-50"
                >
                  {t.common.howItWorks}
                </a>
                <Link
                  href="/assistant"
                  className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium text-teal-700 hover:text-teal-800"
                >
                  {t.common.openAssistant}
                </Link>
              </div>
              <DisclaimerBanner className="max-w-2xl" />
            </div>

            {/* Architecture summary panel (factual, zero fake metrics) */}
            <div className="lg:col-span-5">
              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                  Platform Architecture Principles
                </h2>
                <ul className="mt-4 space-y-3.5 text-sm text-slate-700">
                  {[
                    "Two independently deployed agent networks: Citizen Portal & Scholarship Services.",
                    "Official-source provenance and last-verified timestamps on every scheme record.",
                    "Deterministic Python eligibility engine with three unambiguous outcome states.",
                    "Progressive minimized student profile — no Aadhaar, PAN, or bank details requested.",
                    "Guidance only: zero automated submissions, uploads, or payments.",
                  ].map((point) => (
                    <li key={point} className="flex items-start gap-2.5">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
                      <span>{point}</span>
                    </li>
                  ))}
                </ul>
                <div className="mt-6 flex flex-wrap gap-3 border-t border-slate-100 pt-4 text-xs">
                  <a
                    href="https://www.digitalgujarat.gov.in/"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-navy-800 hover:text-teal-700"
                  >
                    Digital Gujarat
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </a>
                  <a
                    href="https://scholarships.gov.in/"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-navy-800 hover:text-teal-700"
                  >
                    National Scholarship Portal
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </a>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Categories */}
        <section id="categories" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-bold tracking-tight text-navy-950 sm:text-3xl">
              {t.landing.categoriesTitle}
            </h2>
            <p className="mt-2 text-slate-600">{t.landing.categoriesSubtitle}</p>
          </div>
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {categories.map((item) => {
              const Icon = item.icon;
              return (
                <Link key={item.key} href={`/scholarships?category=${item.key}`} className="group">
                  <Card className="h-full transition-colors group-hover:border-teal-600/50">
                    <CardContent className="p-5">
                      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-navy-900/5 text-navy-900 group-hover:bg-teal-50 group-hover:text-teal-700">
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <h3 className="text-base font-semibold text-slate-900">
                        {t.categories[item.key]}
                      </h3>
                      <p className="mt-1.5 text-sm text-slate-600">{item.desc}</p>
                    </CardContent>
                  </Card>
                </Link>
              );
            })}
          </div>
        </section>

        {/* How it works */}
        <section id="how-it-works" className="border-y border-slate-200 bg-surface-canvas py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="max-w-2xl">
              <h2 className="text-2xl font-bold tracking-tight text-navy-950 sm:text-3xl">
                {t.landing.howItWorksTitle}
              </h2>
              <p className="mt-2 text-slate-600">{t.landing.howItWorksSubtitle}</p>
            </div>
            <div className="mt-10 grid gap-6 md:grid-cols-2 lg:grid-cols-4">
              {steps.map((step) => (
                <div key={step.num} className="rounded-xl border border-slate-200 bg-white p-5">
                  <span className="text-xs font-bold tracking-widest text-teal-700">{step.num}</span>
                  <h3 className="mt-2 text-base font-semibold text-slate-900">{step.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">{step.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Features */}
        <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 className="text-2xl font-bold tracking-tight text-navy-950 sm:text-3xl">
            {t.landing.featuresTitle}
          </h2>
          <div className="mt-8 grid gap-6 sm:grid-cols-2">
            {features.map((feat) => {
              const Icon = feat.icon;
              return (
                <div key={feat.title} className="flex gap-4 rounded-xl border border-slate-200 bg-white p-5">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div>
                    <h3 className="text-base font-semibold text-slate-900">{feat.title}</h3>
                    <p className="mt-1 text-sm text-slate-600">{feat.desc}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Trust, privacy, transparency */}
        <section id="trust" className="bg-navy-950 py-16 text-white">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
              {t.landing.trustTitle}
            </h2>
            <p className="mt-2 max-w-2xl text-sm text-slate-300 sm:text-base">
              Built around explicit user control, strict data minimization, and auditable eligibility logic.
            </p>
            <div className="mt-8 grid gap-5 md:grid-cols-3">
              {[
                {
                  title: "Minimal profile data",
                  body: "No Aadhaar, PAN, bank account numbers, IFSC codes, or certificate file uploads are collected in MVP.",
                },
                {
                  title: "Explicit, revocable consent",
                  body: "Consent records are append-only with database-level revocation integrity. Hiding a UI element never revokes backend consent.",
                },
                {
                  title: "Source provenance & freshness",
                  body: "Unknown deadlines are marked Not officially published rather than guessed from prior years.",
                },
              ].map((item) => (
                <div key={item.title} className="rounded-xl border border-white/10 bg-white/5 p-5">
                  <h3 className="text-base font-semibold text-white">{item.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-300">{item.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* FAQ */}
        <section id="faq" className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
          <h2 className="text-2xl font-bold tracking-tight text-navy-950 sm:text-3xl">
            {t.landing.faqTitle}
          </h2>
          <div className="mt-8 divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
            {FAQS.map((faq) => (
              <details key={faq.q} className="group p-5">
                <summary className="cursor-pointer list-none text-sm font-semibold text-slate-900 sm:text-base">
                  {faq.q}
                </summary>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{faq.a}</p>
              </details>
            ))}
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-surface-canvas py-10">
        <div className="mx-auto max-w-6xl space-y-6 px-4 sm:px-6">
          <div className="flex flex-col justify-between gap-6 sm:flex-row sm:items-start">
            <CivicBridgeLogo />
            <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-slate-600">
              <Link href="/scholarships" className="hover:text-navy-900">{t.nav.scholarships}</Link>
              <Link href="/dashboard" className="hover:text-navy-900">{t.nav.dashboard}</Link>
              <Link href="/documents" className="hover:text-navy-900">{t.nav.documents}</Link>
              <Link href="/assistant" className="hover:text-navy-900">{t.nav.assistant}</Link>
              <Link href="/settings" className="hover:text-navy-900">{t.nav.settings}</Link>
            </div>
          </div>
          <p className="border-t border-slate-200 pt-5 text-xs leading-relaxed text-slate-500">
            {t.landing.footerDisclaimer}
          </p>
        </div>
      </footer>
    </div>
  );
}
