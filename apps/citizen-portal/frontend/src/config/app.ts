/**
 * Public frontend configuration.
 * Only NEXT_PUBLIC_* variables are exposed to browser code.
 * Never store API keys, session secrets, or Gemini credentials here.
 */

export const appConfig = {
  appName: "CivicBridge",
  portalApiBase: (
    process.env.NEXT_PUBLIC_PORTAL_API_BASE || "http://127.0.0.1:8000"
  ).replace(/\/+$/, ""),
  scholarshipsApiBase: (
    process.env.NEXT_PUBLIC_SCHOLARSHIPS_API_BASE || "http://127.0.0.1:8001"
  ).replace(/\/+$/, ""),
  scholarshipNetworkUrl:
    process.env.NEXT_PUBLIC_SCHOLARSHIP_NETWORK_URL ||
    "http://localhost:3001/civicbridge_scholarship_services",
  requestTimeoutMs: 15_000,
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
