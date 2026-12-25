"use client";

import { useState } from "react";
import { AlertTriangle, MessageSquare, RotateCcw, Trash2 } from "lucide-react";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { PortalShell } from "@/components/layout/portal-shell";
import { ChatInput, ChatMessage } from "@/components/shared/chat-components";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DisclaimerBanner } from "@/components/ui/status-states";
import {
  deleteAssistantConversation,
  fetchAssistantCsrfToken,
  sendAssistantMessage,
} from "@/lib/api/assistant";
import { useLanguage } from "@/lib/i18n/language-provider";
import type { ChatMessageItem } from "@/types";

const SUGGESTED_PROMPTS = [
  "Which Gujarat state scholarships might apply to a B.Tech student?",
  "What documents are commonly needed for MYSY?",
  "How does CivicBridge handle overlapping family income bands?",
  "Where do I verify official central government scholarship deadlines?",
];

const INITIAL_MESSAGE: ChatMessageItem = {
  id: "sys_intro",
  role: "assistant",
  content:
    "Ask about Gujarat UG/PG scholarships, eligibility criteria, or required documents. Eligibility statuses are calculated deterministically by the C1 rule engine and displayed separately from explanation text. Do not share Aadhaar, PAN, bank account numbers, OTPs, UPI IDs, or passwords.",
  timestamp: new Date().toISOString(),
  status: "sent",
};

export default function AssistantPage() {
  const { t, locale } = useLanguage();
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [deleting, setDeleting] = useState(false);
  // Keep anonymous conversation ID and CSRF token strictly in memory (never web storage).
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessageItem[]>([INITIAL_MESSAGE]);
  const [followUps, setFollowUps] = useState<string[]>([]);

  const handleSend = async (overrideText?: string) => {
    const text = (overrideText ?? input).trim();
    if (!text || sending || deleting) return;

    const userMsg: ChatMessageItem = {
      id: `user_${Date.now()}`,
      role: "user",
      content: text,
      timestamp: new Date().toISOString(),
      status: "sent",
    };

    setInput("");
    setMessages((prev) => [...prev, userMsg]);
    setSending(true);

    try {
      const { data, csrfToken: nextCsrf } = await sendAssistantMessage({
        message: text,
        locale,
        conversationId,
      });

      setConversationId(data.conversation_id);
      if (nextCsrf) {
        setCsrfToken(nextCsrf);
      }
      setFollowUps(data.follow_up_questions ?? []);

      setMessages((prev) => [
        ...prev,
        {
          id: `asst_${Date.now()}`,
          role: "assistant",
          content: data.assistant_message,
          timestamp: new Date().toISOString(),
          status: "sent",
          detectedIntent: data.detected_intent,
          relevantScholarships: data.relevant_scholarships,
          eligibilityResults: data.eligibility_results,
          documentGuidance: data.document_guidance,
          followUpQuestions: data.follow_up_questions,
          clarificationRequired: data.clarification_required,
          translationFallback: data.translation_fallback,
          llmUsed: data.llm_used,
          llmStatus: data.llm_status,
          disclaimer: data.disclaimer,
          sources: data.citations.map((c) => ({
            label: c.scheme_code ? `${c.scheme_code}: ${c.label}` : c.label,
            url: c.source_url,
          })),
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err_${Date.now()}`,
          role: "assistant",
          content:
            err instanceof Error
              ? err.message
              : "The scholarship assistant service returned an error. No answer was fabricated.",
          timestamp: new Date().toISOString(),
          status: "error",
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const handleNewConversation = () => {
    setConversationId(null);
    setFollowUps([]);
    setMessages([{ ...INITIAL_MESSAGE, id: `sys_intro_${Date.now()}` }]);
  };

  const handleDeleteConversation = async () => {
    if (!conversationId || deleting || sending) return;
    setDeleting(true);
    try {
      // Recover session-bound CSRF token in memory if absent (e.g., after reload).
      const activeCsrf = csrfToken ?? (await fetchAssistantCsrfToken());
      setCsrfToken(activeCsrf);
      await deleteAssistantConversation(conversationId, activeCsrf);
      handleNewConversation();
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `del_err_${Date.now()}`,
          role: "assistant",
          content:
            err instanceof Error
              ? err.message
              : "Could not delete the conversation. Please try again.",
          timestamp: new Date().toISOString(),
          status: "error",
        },
      ]);
    } finally {
      setDeleting(false);
    }
  };

  const activeChips = followUps.length > 0 ? followUps.slice(0, 4) : SUGGESTED_PROMPTS;

  return (
    <PortalShell title={t.nav.assistant}>
      <div className="mx-auto flex max-w-4xl flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-2xl font-bold tracking-tight text-navy-950">
                Scholarship assistant
              </h2>
              <Badge variant="teal">Same-origin proxy · Deterministic C1</Badge>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Calls Scholarship Services through the secure server-side proxy with anonymous session scoping and CSRF protection.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <LanguageSwitcher />
            <Button
              variant="outline"
              size="sm"
              onClick={handleNewConversation}
              disabled={sending || deleting}
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              New chat
            </Button>
            {conversationId ? (
              <Button
                variant="outline"
                size="sm"
                onClick={handleDeleteConversation}
                disabled={sending || deleting}
                aria-label="Delete conversation"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                {deleting ? "Deleting..." : "Delete"}
              </Button>
            ) : null}
          </div>
        </div>

        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <p className="leading-relaxed">
            <strong>External LLM providers remain disabled in staging preparation</strong> (grounded deterministic fallback active). Gemini direct browser execution (Phase G) remains <strong>UNVERIFIED</strong>. No provider API keys are exposed to this frontend.
          </p>
        </div>

        <DisclaimerBanner />

        <Card className="flex min-h-[420px] flex-col overflow-hidden">
          <div
            className="flex-1 space-y-4 overflow-y-auto bg-surface-canvas p-4 sm:p-5"
            role="log"
            aria-live="polite"
          >
            {messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center text-slate-500">
                <MessageSquare className="mb-2 h-6 w-6" />
                <p className="text-sm">Ask a scholarship question to begin.</p>
              </div>
            ) : (
              messages.map((msg) => <ChatMessage key={msg.id} message={msg} />)
            )}
            {sending ? (
              <p className="text-xs text-slate-500">Contacting assistant service...</p>
            ) : null}
          </div>

          <div className="space-y-3 border-t border-slate-200 bg-white p-4">
            <div className="flex flex-wrap gap-2">
              {activeChips.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => handleSend(prompt)}
                  disabled={sending || deleting}
                  className="inline-flex min-h-9 items-center rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-left text-xs text-slate-700 transition-colors hover:border-teal-600 hover:bg-teal-50 hover:text-teal-900 disabled:opacity-50"
                >
                  {prompt}
                </button>
              ))}
            </div>
            <ChatInput
              value={input}
              onChange={setInput}
              onSend={() => handleSend()}
              disabled={sending || deleting}
            />
          </div>
        </Card>
      </div>
    </PortalShell>
  );
}
