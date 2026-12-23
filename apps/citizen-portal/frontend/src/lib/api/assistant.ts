import { EndpointUnavailableError } from "@/lib/api/client";
import type { ChatMessageItem, IntegrationStatus, Locale } from "@/types";

/**
 * Open Agentic Web browser runtime & MCP interoperability are deferred to Phase G.
 * Gemini direct browser execution is UNVERIFIED pending a separate protocol experiment.
 * Never hardcode AI replies or expose provider API keys in frontend source/env.
 */
export const ASSISTANT_INTEGRATION_STATUS: IntegrationStatus = "unavailable";

export const GEMINI_BROWSER_STATUS = "UNVERIFIED" as const;

export async function sendAssistantMessage(_payload: {
  message: string;
  locale: Locale;
  history: ChatMessageItem[];
}): Promise<ChatMessageItem> {
  void _payload;
  throw new EndpointUnavailableError(
    "Open Agentic Web browser runtime (Phase G — Gemini browser execution is UNVERIFIED)"
  );
}
