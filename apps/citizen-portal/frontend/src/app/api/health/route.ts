import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

/** Container/ingress liveness probe. Exposes no configuration, secrets, or upstream details. */
export function GET(): NextResponse {
  return NextResponse.json(
    { status: "ok", service: "citizen-portal-frontend" },
    { status: 200, headers: { "Cache-Control": "no-store" } }
  );
}
