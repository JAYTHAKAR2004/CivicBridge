"use client";

import { useState } from "react";
import { AlertTriangle, MessageSquare, RotateCcw } from "lucide-react";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { PortalShell } from "@/components/layout/portal-shell";
import { ChatInput, ChatMessage } from "@/components/shared/chat-components";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DisclaimerBanner } from "@/components/ui/status-states";
import { sendAssistantMessage } from "@/lib/api/assistant";
import { useLanguage } from "@/lib/i18n/language-provider";
import type { ChatMessageItem } from "@/types";

const SUGGESTED_PROMPTS = [
  "Which Gujarat state scholarships might apply to a B.Tech student?",
  "What documents are commonly needed for means-based scholarships?",
  "How does CivicBridge handle overlapping family income bands?",
  "Where do I verify official central government scholarship deadlines?",
];

export default function AssistantPage() {
  const { t, locale } = useLanguage();
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState<ChatMessageItem[]>([
    {
      id: "sys_intro",
      role: "assistant",
      content:
        "Welcome to the CivicBridge Scholarship Assistant workspace. Live AI orchestration runs through the Open Agentic Web browser runtime in Phase G, so responses are not generated yet. You can preview the conversation flow below.",
      timestamp: new Date().toISOString(),
      status: "unavailable",
    },
  ]);

  const handleSend = async (overrideText?: string) => {
    const text = (overrideText ?? input).trim();
    if (!text || sending) return;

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
      const reply = await sendAssistantMessage({
        message: text,
        locale,
        history: messages,
      });
      setMessages((prev) => [...prev, reply]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `unavail_${Date.now()}`,
          role: "assistant",
          content:
            err instanceof Error
              ? err.message
              : "The AI scholarship assistant backend is not yet available. No hardcoded answer was fabricated.",
          timestamp: new Date().toISOString(),
          status: "unavailable",
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <PortalShell title={t.nav.assistant}>
      <div className="mx-auto flex max-w-4xl flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-2xl font-bold tracking-tight text-navy-950">
                Scholarship assistant
              </h2>
              <Badge variant="warning">Phase G · Not connected</Badge>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Designed for the Open Agentic Web browser runtime with explicit consent before contacting Scholarship Services.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <LanguageSwitcher />
            <Button
              variant="outline"
              size="sm"
              onClick={() => setMessages((prev) => prev.slice(0, 1))}
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Clear
            </Button>
          </div>
        </div>

        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <p className="leading-relaxed">
            <strong>Gemini direct browser execution is UNVERIFIED</strong> pending a separate protocol experiment (CORS, OpenAI-compatible streaming, tool calling, and conformance checks). No provider API keys are embedded in this frontend.
          </p>
        </div>

        <DisclaimerBanner />

        <Card className="flex min-h-[420px] flex-col overflow-hidden">
          <div className="flex-1 space-y-4 overflow-y-auto bg-surface-canvas p-4 sm:p-5" role="log" aria-live="polite">
            {messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center text-slate-500">
                <MessageSquare className="mb-2 h-6 w-6" />
                <p className="text-sm">Ask a scholarship question to preview the flow.</p>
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
              {SUGGESTED_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => handleSend(prompt)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-700 transition-colors hover:border-teal-600 hover:bg-teal-50 hover:text-teal-900"
                >
                  {prompt}
                </button>
              ))}
            </div>
            <ChatInput
              value={input}
              onChange={setInput}
              onSend={() => handleSend()}
              disabled={sending}
            />
          </div>
        </Card>
      </div>
    </PortalShell>
  );
}
