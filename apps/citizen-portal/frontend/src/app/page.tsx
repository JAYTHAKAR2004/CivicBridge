"use client";

import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  ClipboardCheck,
  ExternalLink,
  HelpCircle,
  Lock,
  Scale,
  XCircle,
} from "lucide-react";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { CivicHeroIllustration } from "@/components/shared/civic-hero-illustration";
import { Badge } from "@/components/ui/badge";
import { CivicBridgeLogo } from "@/components/ui/civic-logo";
import { DisclaimerBanner } from "@/components/ui/status-states";
import { useLanguage } from "@/lib/i18n/language-provider";

const FEATURED_SCHEMES = [
  {
    code: "GJ-MYSY-UG",
    name: "Mukhyamantri Yuva Swavalamban Yojana (MYSY)",
    provider: "Government of Gujarat — Higher & Technical Education",
    coverage: "Gujarat State",
    level: "UG",
    highlight: "Tuition, hostel & book assistance for meritorious Gujarat students (family income ≤ ₹6,00,000/yr).",
    accent: "forest" as const,
  },
  {
    code: "IN-PM-USP-CSSS",
    name: "PM-USP Central Sector Scheme of Scholarship",
    provider: "Ministry of Education, Government of India",
    coverage: "Central Government",
    level: "UG / PG",
    highlight: "Merit-cum-means support for students above the 80th percentile of Class 12 board streams.",
    accent: "indigo" as const,
  },
  {
    code: "IN-AICTE-PRAGATI-DEG",
    name: "AICTE Pragati Scholarship for Girl Students (Degree)",
    provider: "All India Council for Technical Education (AICTE)",
    coverage: "Central Government",
    level: "UG Technical",
    highlight: "₹50,000/year assistance for eligible female students admitted to AICTE-approved technical degrees.",
    accent: "terracotta" as const,
  },
  {
    code: "GJ-PMS-SC",
    name: "Post-Matric Scholarship for SC Students (Gujarat)",
    provider: "Social Justice & Empowerment Department, Gujarat",
    coverage: "Gujarat State",
    level: "UG / PG",
    highlight: "Compulsory non-refundable fee reimbursement and maintenance allowance for eligible SC students.",
    accent: "forest" as const,
  },
];

const FAQS = [
  {
    q: "Does CivicBridge approve or submit scholarship applications?",
    a: "No. CivicBridge provides guidance, eligibility explanations, and document checklists based on recorded official criteria. You always submit applications directly on the official government portal, and only the issuing authority determines approval.",
  },
  {
    q: "How are eligibility results determined?",
    a: "Eligibility outcomes are evaluated exclusively by a deterministic Python rule engine on the Scholarship Services backend—never guessed by an AI model. Every result is one of three statuses: Potentially eligible, Not eligible based on known criteria, or Insufficient information.",
  },
  {
    q: "Do I have to create an account to explore scholarships?",
    a: "No. Scholarship discovery, deterministic eligibility checks, document checklists, and grounded guidance are guest-first. Accounts are optional.",
  },
  {
    q: "What personal information do you avoid collecting?",
    a: "CivicBridge follows progressive data minimization. It never requests Aadhaar numbers, PAN cards, bank account numbers, IFSC codes, or uploaded certificate scans.",
  },
];

export default function LandingPage() {
  const { t } = useLanguage();

  return (
    <div className="flex min-h-screen flex-col bg-ivory text-ink-primary">
      {/* Editorial Top Header */}
      <header className="sticky top-0 z-30 border-b border-border-subtle bg-ivory/95 backdrop-blur-xs">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
          <CivicBridgeLogo className="shrink-0" />
          <nav
            aria-label="Landing navigation"
            className="hidden items-center gap-7 text-sm font-medium text-ink-secondary lg:flex"
          >
            <a href="#how-it-works" className="whitespace-nowrap transition-colors hover:text-navy-900">
              {t.common.howItWorks}
            </a>
            <a href="#featured" className="whitespace-nowrap transition-colors hover:text-navy-900">
              Scholarships
            </a>
            <a href="#eligibility-guidance" className="whitespace-nowrap transition-colors hover:text-navy-900">
              Eligibility
            </a>
            <a href="#trust" className="whitespace-nowrap transition-colors hover:text-navy-900">
              Trust &amp; Privacy
            </a>
            <Link href="/dashboard" className="whitespace-nowrap transition-colors hover:text-navy-900">
              {t.nav.dashboard}
            </Link>
          </nav>
          <div className="flex shrink-0 items-center gap-2 sm:gap-2.5">
            <LanguageSwitcher compact />
            <Link
              href="/login"
              className="inline-flex h-9 items-center whitespace-nowrap rounded-md border border-border-strong bg-white px-3 text-xs font-semibold text-navy-900 transition-colors hover:bg-sand-light sm:text-sm"
            >
              {t.common.signIn}
            </Link>
            <Link
              href="/register"
              className="hidden h-9 items-center whitespace-nowrap rounded-md bg-navy-900 px-3.5 text-sm font-semibold text-white transition-colors hover:bg-navy-800 sm:inline-flex"
            >
              {t.common.createAccount}
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* 1. HERO — Editorial Asymmetric Split */}
        <section className="civic-jaali-bg border-b border-border-subtle">
          <div className="mx-auto grid max-w-6xl gap-12 px-4 py-14 sm:px-6 lg:grid-cols-12 lg:items-center lg:py-20">
            <div className="space-y-6 lg:col-span-7">
              <div className="flex items-center gap-3">
                <span className="h-[2px] w-8 bg-terracotta-600" aria-hidden="true" />
                <p className="civic-eyebrow">OPPORTUNITY SHOULD BE ACCESSIBLE.</p>
              </div>
              <h1 className="text-4xl font-extrabold tracking-tight text-navy-900 sm:text-5xl lg:text-[3.35rem] lg:leading-[1.08]">
                Your future deserves every opportunity.
              </h1>
              <p className="max-w-xl text-base leading-relaxed text-ink-secondary sm:text-lg">
                {t.landing.heroSubtitle}
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Link
                  href="/scholarships"
                  className="inline-flex h-11 items-center gap-2 rounded-md bg-navy-900 px-5 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(24,43,73,0.2)] transition-all hover:bg-navy-800"
                >
                  {t.common.exploreScholarships}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <a
                  href="#eligibility-guidance"
                  className="inline-flex h-11 items-center gap-2 rounded-md border border-navy-900/30 bg-white px-5 text-sm font-semibold text-navy-900 transition-colors hover:border-navy-900 hover:bg-sand-light"
                >
                  Understand Eligibility
                </a>
                <Link
                  href="/assistant"
                  className="inline-flex h-11 items-center gap-1.5 px-3 text-sm font-semibold text-teal-700 transition-colors hover:text-teal-800"
                >
                  {t.common.openAssistant}
                  <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </div>

              <DisclaimerBanner className="max-w-xl" />
            </div>

            <div className="lg:col-span-5">
              <CivicHeroIllustration />
            </div>
          </div>
        </section>

        {/* 2. VERIFIED PLATFORM FACTS STRIP (100% Real Application Data) */}
        <section className="border-b border-border-subtle bg-white">
          <div className="mx-auto grid max-w-6xl divide-y divide-border-subtle px-4 sm:grid-cols-2 sm:divide-x sm:divide-y-0 sm:px-6 lg:grid-cols-4">
            {[
              {
                value: "5",
                label: "Verified Scholarship Schemes",
                sub: "Curated Gujarat state & central records (drafts excluded)",
              },
              {
                value: "3",
                label: "Deterministic Rule Outcomes",
                sub: "Potentially eligible, Not eligible, or Insufficient info",
              },
              {
                value: "3",
                label: "Languages Supported",
                sub: "English, ગુજરાતી (Gujarati), and हिन्दी (Hindi)",
              },
              {
                value: "₹0",
                label: "Cost to Students",
                sub: "Public-interest guidance directing to official portals",
              },
            ].map((stat) => (
              <div key={stat.label} className="px-4 py-6 sm:px-6">
                <p className="font-[family-name:var(--font-display)] text-3xl font-extrabold tracking-tight text-navy-900">
                  {stat.value}
                </p>
                <p className="mt-1 text-sm font-semibold text-navy-900">{stat.label}</p>
                <p className="mt-0.5 text-xs leading-relaxed text-ink-muted">{stat.sub}</p>
              </div>
            ))}
          </div>
        </section>

        {/* 3. SCHOLARSHIP DISCOVERY INTRODUCTION + TAXONOMY */}
        <section id="categories" className="border-b border-border-subtle bg-ivory py-16 lg:py-20">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 sm:px-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-5">
              <p className="civic-eyebrow">SCHOLARSHIP DIRECTORY</p>
              <h2 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                Built for Gujarat&apos;s undergraduate and postgraduate students.
              </h2>
              <p className="text-sm leading-relaxed text-ink-secondary sm:text-base">
                Instead of piecing together PDFs across Digital Gujarat, AICTE, and the National
                Scholarship Portal, CivicBridge organizes verified eligibility rules, benefits, and
                document requirements in one structured civic directory.
              </p>
              <div className="pt-2">
                <Link
                  href="/scholarships"
                  className="inline-flex items-center gap-1.5 text-sm font-semibold text-teal-700 hover:text-teal-800"
                >
                  Browse the full verified directory
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:col-span-7">
              {[
                {
                  title: "Merit-Based Schemes",
                  desc: "Academic percentile and marks thresholds verified against official guidelines (e.g., MYSY, PM-USP CSSS).",
                },
                {
                  title: "Means & Income-Based",
                  desc: "Annual family income ceilings evaluated deterministically with transparent INR thresholds.",
                },
                {
                  title: "Category-Specific Support",
                  desc: "Gujarat Post-Matric scholarships for SC and ST students with verified caste and domicile criteria.",
                },
                {
                  title: "Women & Special Programs",
                  desc: "Targeted central schemes such as AICTE Pragati supporting women in technical degree programs.",
                },
              ].map((item) => (
                <div
                  key={item.title}
                  className="rounded-lg border border-border-subtle bg-white p-5 transition-colors hover:border-border-strong"
                >
                  <h3 className="text-base font-bold text-navy-900">{item.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-ink-secondary">{item.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 4. HOW CIVICBRIDGE WORKS — Three Clear Editorial Steps */}
        <section id="how-it-works" className="border-b border-border-subtle bg-white py-16 lg:py-20">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="max-w-2xl space-y-2">
              <p className="civic-eyebrow">HOW IT WORKS</p>
              <h2 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                Three structured steps from discovery to official portal.
              </h2>
            </div>

            <div className="mt-10 grid gap-8 border-t border-border-subtle pt-10 md:grid-cols-3">
              {[
                {
                  num: "01",
                  title: "Discover verified schemes",
                  desc: "Filter Gujarat state and central scholarships by education level (UG/PG), coverage, category, and income cap. Draft or unverified schemes are excluded.",
                },
                {
                  num: "02",
                  title: "Run deterministic eligibility",
                  desc: "Enter only the non-PII attributes required for a scheme. Our Python rule engine evaluates every criterion transparently without AI guesswork.",
                },
                {
                  num: "03",
                  title: "Prepare documents & apply officially",
                  desc: "Review mandatory vs. conditional document checklists in English, Gujarati, or Hindi, then navigate straight to Digital Gujarat or NSP to apply.",
                },
              ].map((step) => (
                <div key={step.num} className="space-y-3">
                  <span className="inline-block font-[family-name:var(--font-display)] text-sm font-extrabold tracking-widest text-terracotta-700">
                    STEP {step.num}
                  </span>
                  <h3 className="text-lg font-bold text-navy-900">{step.title}</h3>
                  <p className="text-sm leading-relaxed text-ink-secondary">{step.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 5. FEATURED SCHOLARSHIP OPPORTUNITIES */}
        <section id="featured" className="border-b border-border-subtle bg-ivory py-16 lg:py-20">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
              <div className="max-w-2xl space-y-2">
                <p className="civic-eyebrow">FEATURED OPPORTUNITIES</p>
                <h2 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                  Verified Gujarat &amp; Central scholarships you can inspect today.
                </h2>
              </div>
              <Link
                href="/scholarships"
                className="inline-flex items-center gap-1.5 text-sm font-semibold text-navy-900 hover:text-teal-700"
              >
                View all verified schemes
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>

            <div className="mt-8 grid gap-5 md:grid-cols-2">
              {FEATURED_SCHEMES.map((scheme) => (
                <article
                  key={scheme.code}
                  className={`flex flex-col justify-between rounded-lg border border-border-subtle border-l-4 bg-white p-6 transition-all hover:shadow-[0_6px_18px_rgba(24,43,73,0.06)] ${
                    scheme.accent === "forest"
                      ? "border-l-teal-700"
                      : scheme.accent === "terracotta"
                      ? "border-l-terracotta-600"
                      : "border-l-navy-900"
                  }`}
                >
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={scheme.accent === "forest" ? "teal" : "navy"}>
                        {scheme.coverage}
                      </Badge>
                      <Badge variant="neutral">{scheme.level}</Badge>
                    </div>
                    <h3 className="pt-1 text-lg font-bold text-navy-900">
                      <Link
                        href={`/scholarships/${scheme.code}`}
                        className="hover:text-teal-700"
                      >
                        {scheme.name}
                      </Link>
                    </h3>
                    <p className="text-xs font-medium text-ink-muted">{scheme.provider}</p>
                    <p className="pt-1 text-sm leading-relaxed text-ink-secondary">
                      {scheme.highlight}
                    </p>
                  </div>
                  <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-border-subtle pt-4 text-xs font-semibold">
                    <Link
                      href={`/scholarships/${scheme.code}`}
                      className="text-navy-900 hover:text-teal-700"
                    >
                      View dossier →
                    </Link>
                    <Link
                      href={`/eligibility/${scheme.code}`}
                      className="text-teal-700 hover:text-teal-800"
                    >
                      Check eligibility
                    </Link>
                    <Link
                      href={`/documents?scheme=${scheme.code}`}
                      className="text-ink-muted hover:text-navy-900"
                    >
                      Documents
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* 6. ELIGIBILITY GUIDANCE EXPLANATION */}
        <section id="eligibility-guidance" className="border-b border-border-subtle bg-white py-16 lg:py-20">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
              <div className="space-y-3 lg:col-span-5">
                <p className="civic-eyebrow">DETERMINISTIC ENGINE</p>
                <h2 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                  Clear eligibility answers—never AI guesswork.
                </h2>
                <p className="text-sm leading-relaxed text-ink-secondary sm:text-base">
                  Every scheme&apos;s criteria are evaluated by a deterministic Python rule engine.
                  Every criterion is shown with its official source and verification timestamp so
                  students and parents understand <em>why</em> an outcome was reached.
                </p>
                <div className="pt-2">
                  <Link
                    href="/eligibility/GJ-MYSY-UG"
                    className="inline-flex h-10 items-center gap-2 rounded-md bg-teal-700 px-4 text-sm font-semibold text-white transition-colors hover:bg-teal-600"
                  >
                    <Scale className="h-4 w-4" aria-hidden="true" />
                    Try MYSY Eligibility Check
                  </Link>
                </div>
              </div>

              <div className="space-y-3.5 lg:col-span-7">
                <div className="flex items-start gap-4 rounded-lg border border-teal-200 bg-teal-50/70 p-4">
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-teal-700" aria-hidden="true" />
                  <div>
                    <p className="text-sm font-bold text-teal-800">Potentially eligible</p>
                    <p className="mt-0.5 text-sm text-ink-secondary">
                      All recorded mandatory rule groups are satisfied based on your provided details,
                      subject to official government verification.
                    </p>
                  </div>
                </div>
                <div className="flex items-start gap-4 rounded-lg border border-red-200 bg-red-50/70 p-4">
                  <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-700" aria-hidden="true" />
                  <div>
                    <p className="text-sm font-bold text-red-900">Not eligible based on known criteria</p>
                    <p className="mt-0.5 text-sm text-ink-secondary">
                      One or more recorded mandatory thresholds (such as income ceiling or education level)
                      are not met, with the exact unmet rule explained clearly.
                    </p>
                  </div>
                </div>
                <div className="flex items-start gap-4 rounded-lg border border-terracotta-200 bg-terracotta-50/80 p-4">
                  <HelpCircle className="mt-0.5 h-5 w-5 shrink-0 text-terracotta-700" aria-hidden="true" />
                  <div>
                    <p className="text-sm font-bold text-navy-900">Insufficient information</p>
                    <p className="mt-0.5 text-sm text-ink-secondary">
                      Required attributes (such as exact income or Class 12 percentile) are missing
                      and listed explicitly so you know what to verify next.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 7. DOCUMENT PREPARATION & MULTILINGUAL ACCESSIBILITY */}
        <section className="border-b border-border-subtle bg-ivory py-16 lg:py-20">
          <div className="mx-auto grid max-w-6xl gap-8 px-4 sm:px-6 lg:grid-cols-2">
            {/* Document Preparation */}
            <div className="flex flex-col justify-between rounded-lg border border-border-subtle bg-white p-7">
              <div className="space-y-3">
                <p className="civic-eyebrow">DOCUMENT PREPARATION</p>
                <h2 className="text-2xl font-bold tracking-tight text-navy-900">
                  Know every mandatory and conditional document upfront.
                </h2>
                <p className="text-sm leading-relaxed text-ink-secondary">
                  Each scholarship includes a structured checklist separating mandatory paperwork
                  (such as Mamlatdar income certificates or caste certificates) from conditional
                  documents (like hostel fee receipts), without ever asking you to upload scans.
                </p>
              </div>
              <div className="mt-6 border-t border-border-subtle pt-4">
                <Link
                  href="/documents"
                  className="inline-flex items-center gap-2 text-sm font-semibold text-navy-900 hover:text-teal-700"
                >
                  <ClipboardCheck className="h-4 w-4 text-teal-700" aria-hidden="true" />
                  Open document guidance workspace
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </div>
            </div>

            {/* Multilingual Accessibility */}
            <div className="flex flex-col justify-between rounded-lg border border-border-subtle bg-white p-7">
              <div className="space-y-3">
                <p className="civic-eyebrow">MULTILINGUAL ACCESSIBILITY</p>
                <h2 className="text-2xl font-bold tracking-tight text-navy-900">
                  Designed for English, Gujarati, and Hindi readers.
                </h2>
                <p className="text-sm leading-relaxed text-ink-secondary">
                  CivicBridge loads dedicated Noto Sans Gujarati and Noto Sans Devanagari fonts with
                  generous line-height so students and families across Gujarat can read comfortably.
                </p>
                <div className="grid gap-2.5 pt-2 sm:grid-cols-3">
                  <div className="rounded-md border border-border-subtle bg-ivory px-3 py-2.5">
                    <span className="block text-[10px] font-bold uppercase tracking-wider text-ink-muted">
                      English
                    </span>
                    <span className="text-sm font-semibold text-navy-900">Scholarships</span>
                  </div>
                  <div className="rounded-md border border-border-subtle bg-ivory px-3 py-2.5">
                    <span className="block text-[10px] font-bold uppercase tracking-wider text-ink-muted">
                      Gujarati
                    </span>
                    <span className="text-sm font-semibold leading-relaxed text-navy-900">
                      શિષ્યવૃત્તિ માર્ગદર્શન
                    </span>
                  </div>
                  <div className="rounded-md border border-border-subtle bg-ivory px-3 py-2.5">
                    <span className="block text-[10px] font-bold uppercase tracking-wider text-ink-muted">
                      Hindi
                    </span>
                    <span className="text-sm font-semibold leading-relaxed text-navy-900">
                      छात्रवृत्ति मार्गदर्शन
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 8. TRUST, PRIVACY & FAQ */}
        <section id="trust" className="border-b border-border-subtle bg-white py-16 lg:py-20">
          <div className="mx-auto grid max-w-6xl gap-12 px-4 sm:px-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-5">
              <p className="civic-eyebrow">TRUST &amp; TRANSPARENCY</p>
              <h2 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                Privacy-first civic architecture.
              </h2>
              <ul className="space-y-3 pt-2 text-sm text-ink-secondary">
                {[
                  "Never asks for Aadhaar, PAN, bank account numbers, or uploaded ID scans.",
                  "Automatic pre-egress PII and UPI identifier redaction in assistant conversations.",
                  "HttpOnly, SameSite=Lax server-managed sessions with CSRF and Origin validation.",
                  "Every scholarship links directly to Digital Gujarat, NSP, or AICTE official portals.",
                ].map((point) => (
                  <li key={point} className="flex items-start gap-2.5">
                    <Lock className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
                    <span>{point}</span>
                  </li>
                ))}
              </ul>
              <div className="flex flex-wrap gap-4 pt-3 text-xs font-semibold">
                <a
                  href="https://www.digitalgujarat.gov.in/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-navy-900 hover:text-teal-700"
                >
                  Digital Gujarat
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
                <a
                  href="https://scholarships.gov.in/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-navy-900 hover:text-teal-700"
                >
                  National Scholarship Portal
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
              </div>
            </div>

            <div id="faq" className="space-y-4 lg:col-span-7">
              <p className="civic-eyebrow">FREQUENTLY ASKED QUESTIONS</p>
              <div className="divide-y divide-border-subtle border-y border-border-subtle">
                {FAQS.map((item) => (
                  <div key={item.q} className="py-4">
                    <h3 className="text-sm font-bold text-navy-900">{item.q}</h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-ink-secondary">{item.a}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* 9. STRONG FINAL CTA ON DEEP INDIGO */}
        <section className="bg-navy-900 py-14 text-ivory lg:py-16">
          <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 px-4 sm:px-6 lg:flex-row lg:items-center">
            <div className="max-w-2xl space-y-2">
              <p className="text-xs font-bold uppercase tracking-[0.14em] text-terracotta-500">
                START YOUR DISCOVERY
              </p>
              <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
                Find verified scholarships and check your eligibility in minutes.
              </h2>
              <p className="text-sm leading-relaxed text-navy-100">
                Free, transparent, and grounded in official Gujarat &amp; Central scheme guidelines.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <Link
                href="/scholarships"
                className="inline-flex h-11 items-center gap-2 rounded-md bg-white px-5 text-sm font-semibold text-navy-900 transition-colors hover:bg-ivory"
              >
                {t.common.exploreScholarships}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                href="/assistant"
                className="inline-flex h-11 items-center gap-2 rounded-md border border-white/30 px-5 text-sm font-semibold text-white transition-colors hover:bg-white/10"
              >
                {t.common.openAssistant}
              </Link>
            </div>
          </div>
        </section>
      </main>

      {/* Elegant Civic Editorial Footer */}
      <footer className="border-t border-border-subtle bg-ivory py-10">
        <div className="mx-auto flex max-w-6xl flex-col justify-between gap-6 px-4 sm:px-6 md:flex-row md:items-center">
          <div className="space-y-1.5">
            <CivicBridgeLogo />
            <p className="max-w-md text-xs leading-relaxed text-ink-muted">
              CivicBridge is an educational guidance platform for undergraduate and postgraduate
              students in Gujarat. It does not issue awards or submit applications.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-5 text-xs font-semibold text-ink-secondary">
            <Link href="/scholarships" className="hover:text-navy-900">Scholarships</Link>
            <Link href="/documents" className="hover:text-navy-900">Documents</Link>
            <Link href="/assistant" className="hover:text-navy-900">Assistant</Link>
            <Link href="/dashboard" className="hover:text-navy-900">Dashboard</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
