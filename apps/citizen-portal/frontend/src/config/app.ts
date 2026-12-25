/**
 * Public frontend configuration.
 * Only NEXT_PUBLIC_* variables are exposed to browser code (and are inlined at BUILD time).
 * Never store API keys, session secrets, internal backend URLs, or Gemini credentials here.
 * The internal Scholarship Services URL is server-only (`SCHOLARSHIPS_INTERNAL_API_BASE`)
 * and is read exclusively by the `/api/assistant/*` route handler.
 */

const isProductionBuild = process.env.NODE_ENV === "production";

function normalizePublicBase(raw: string | undefined): string {
  return (raw ?? "").trim().replace(/\/+$/, "");
}

/**
 * Localhost fallbacks exist for local development and tests only.
 * Production builds must receive explicit public URLs (build args / environment).
 */
function resolvePublicBase(
  raw: string | undefined,
  devFallback: string,
  name: string,
  required: boolean
): string {
  const value = normalizePublicBase(raw);
  if (value) {
    let parsed: URL;
    try {
      parsed = new URL(value);
    } catch {
      throw new Error(`${name} must be an absolute http(s) URL.`);
    }
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error(`${name} must use http or https.`);
    }
    if (parsed.username || parsed.password) {
      throw new Error(`${name} must not contain credentials.`);
    }
    return value;
  }
  if (!isProductionBuild) return devFallback;
  if (required) {
    throw new Error(`${name} must be set for production builds.`);
  }
  return "";
}

export const appConfig = {
  appName: "CivicBridge",
  portalApiBase: resolvePublicBase(
    process.env.NEXT_PUBLIC_PORTAL_API_BASE,
    "http://127.0.0.1:8000",
    "NEXT_PUBLIC_PORTAL_API_BASE",
    false
  ),
  scholarshipsApiBase: resolvePublicBase(
    process.env.NEXT_PUBLIC_SCHOLARSHIPS_API_BASE,
    "http://127.0.0.1:8001",
    "NEXT_PUBLIC_SCHOLARSHIPS_API_BASE",
    false
  ),
  scholarshipNetworkUrl: resolvePublicBase(
    process.env.NEXT_PUBLIC_SCHOLARSHIP_NETWORK_URL,
    "http://localhost:3001/civicbridge_scholarship_services",
    "NEXT_PUBLIC_SCHOLARSHIP_NETWORK_URL",
    false
  ),
  // 50s browser timeout exceeds the 45s server-side proxy timeout (for Render Free cold starts)
  // while remaining inside Vercel's 60s function limit; warm requests still return immediately.
  requestTimeoutMs: 50_000,
  maxSearchTopK: 20,
  defaultSearchTopK: 10,
  maxPageSize: 50,
  maxQueryChars: 1000,
  maxDelegatedRequestChars: 140,
} as const;

export const PROVISIONAL_INCOME_BANDS = [
  { value: "below_1_lakh", label: "Below ₹1,00,000 / year", range: "[0, 100000)" },
  { value: "1_to_2_lakh", label: "₹1,00,000 – ₹1,99,999 / year", range: "[100000, 200000)" },
  { value: "2_to_3_lakh", label: "₹2,00,000 – ₹2,99,999 / year", range: "[200000, 300000)" },
  { value: "3_to_6_lakh", label: "₹3,00,000 – ₹5,99,999 / year", range: "[300000, 600000)" },
  { value: "6_to_8_lakh", label: "₹6,00,000 – ₹7,99,999 / year", range: "[600000, 800000)" },
  { value: "8_to_10_lakh", label: "₹8,00,000 – ₹9,99,999 / year", range: "[800000, 1000000)" },
  { value: "above_10_lakh", label: "₹10,00,000 and above / year", range: "[1000000, ∞)" },
] as const;

export type IncomeBandValue = (typeof PROVISIONAL_INCOME_BANDS)[number]["value"];
