"use client";
import React, { useEffect, useState, useRef } from "react";
import { MessageCircle, Send, Loader2, Bot, User } from "lucide-react";
import BottomNav from "@/components/ui/BottomNav";
import { FormattedMessage } from "@/components/ask/FormattedMessage";
import { useRequireAuth } from "@/hooks/useRequireAuth";
import { API_BASE, fetchWithAuth, getErrorMessage } from "@/lib/api";
import { getCurrentCoords } from "@/lib/location";

const BASE = API_BASE;

type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: string[];
  streaming?: boolean;
};

const SUGGESTED = [
  "Is it safe to exercise outside today?",
  "What can I do to reduce indoor pollution?",
  "How does PM2.5 affect children?",
  "Should I wear a mask today?",
];

export default function AskPage() {
  const accessToken = useRequireAuth();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [sessionId, setSessionId] = useState("");
  const [coords, setCoords] = useState<{ lat: number; lon: number } | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    const id = window.setTimeout(() => setSessionId(crypto.randomUUID()), 0);
    void getCurrentCoords().then(({ lat, lon, isFallback }) => {
      if (active && !isFallback) setCoords({ lat, lon });
    });
    return () => {
      active = false;
      window.clearTimeout(id);
    };
  }, []);

  useEffect(() => {
    if (!accessToken) return;
    const id = window.setTimeout(() => {
      setMessages([
        {
          id: "welcome",
          role: "assistant",
          content: "Hi! I am BreatheWise AI. Ask me anything about air quality, health risks, or protective actions for your household today.",
        },
      ]);
    }, 0);
    return () => window.clearTimeout(id);
  }, [accessToken]);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  async function sendMessage(text: string) {
    if (!text.trim() || streaming) return;
    const userMsg: Message = { id: crypto.randomUUID(), role: "user", content: text };
    const assistantId = crypto.randomUUID();
    setMessages((prev) => [...prev, userMsg, { id: assistantId, role: "assistant", content: "", streaming: true }]);
    setInput(""); setStreaming(true);
    try {
      const initRes = await fetchWithAuth(`${BASE}/questions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: text,
          session_id: sessionId,
          ...(coords ? { lat: coords.lat, lon: coords.lon } : {}),
        }),
      });
      if (!initRes.ok) throw new Error("Failed to submit question");
      const initData = (await initRes.json()) as { question_id: string };
      const questionId = initData.question_id;

      const streamRes = await fetchWithAuth(`${BASE}/questions/stream?question_id=${questionId}&session_id=${sessionId}`);
      if (!streamRes.body) throw new Error("No stream");
      const reader = streamRes.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";
        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const data = line.slice(6).trim();
            if (data === "[DONE]") break;
            try {
              const parsed = JSON.parse(data) as { type: string; content?: string; citations?: string[] };
              if (parsed.type === "token" && parsed.content) {
                setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, content: m.content + parsed.content } : m));
              } else if (parsed.type === "citations" && parsed.citations) {
                setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, citations: parsed.citations } : m));
              }
            } catch { /* ignore parse errors */ }
          }
        }
      }
    } catch (err: unknown) {
      const msg = getErrorMessage(err, "Sorry, I could not process your question.");
      setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, content: msg, streaming: false } : m));
    } finally {
      setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, streaming: false } : m));
      setStreaming(false);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void sendMessage(input); }
  }

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col pb-16">
      <header className="bg-white border-b border-gray-200 px-4 py-3 flex items-center gap-2 sticky top-0 z-10">
        <MessageCircle className="text-sky-600 w-5 h-5" aria-hidden="true" />
        <h1 className="font-bold text-gray-900">Ask AI</h1>
        <span className="ml-auto text-xs text-gray-700 bg-gray-100 px-2 py-0.5 rounded-full">Powered by Gemini</span>
      </header>

      <main className="flex-1 overflow-y-auto px-4 py-4 space-y-4 max-w-lg mx-auto w-full" aria-live="polite">
        {messages.length <= 1 && (
          <div className="space-y-2">
            <p className="text-xs text-gray-600 text-center">Suggested questions</p>
            {SUGGESTED.map((s) => (
              <button
                type="button"
                key={s}
                onClick={() => sendMessage(s)}
                className="w-full text-left text-sm text-sky-900 bg-sky-50 border border-sky-200 rounded-xl px-3 py-2.5 hover:bg-sky-100 transition-colors"
              >
                {s}
              </button>
            ))}
          </div>
        )}
        {messages.map((msg) => (
          <div key={msg.id} className={`flex gap-2.5 ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            {msg.role === "assistant" && (
              <div className="w-7 h-7 rounded-full bg-sky-100 flex items-center justify-center flex-shrink-0 mt-0.5" aria-hidden="true">
                <Bot className="w-4 h-4 text-sky-700" />
              </div>
            )}
            <div className="max-w-[85%]">
              <div className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${msg.role === "user" ? "bg-sky-600 text-white rounded-br-sm" : "bg-white border border-gray-200 shadow-sm text-gray-800 rounded-bl-sm"}`}>
                {msg.content ? (
                  msg.role === "assistant" ? <FormattedMessage content={msg.content} /> : <span>{msg.content}</span>
                ) : (msg.streaming && (
                  <span className="inline-flex gap-0.5" role="status" aria-label="Generating answer">
                    {[0, 150, 300].map((d) => (
                      <span key={d} className="w-1.5 h-1.5 bg-sky-500 rounded-full animate-bounce" style={{ animationDelay: `${d}ms` }} />
                    ))}
                  </span>
                ))}
              </div>
              {msg.citations && msg.citations.length > 0 && (
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {msg.citations.map((c, i) => (
                    <span key={i} className="text-xs bg-gray-100 text-gray-700 px-2 py-0.5 rounded-full">[{i + 1}] {c}</span>
                  ))}
                </div>
              )}
            </div>
            {msg.role === "user" && (
              <div className="w-7 h-7 rounded-full bg-gray-200 flex items-center justify-center flex-shrink-0 mt-0.5" aria-hidden="true">
                <User className="w-4 h-4 text-gray-600" />
              </div>
            )}
          </div>
        ))}
        <div ref={bottomRef} />
      </main>

      <div className="bg-white border-t border-gray-200 px-4 py-3 max-w-lg mx-auto w-full">
        <div className="flex items-end gap-2">
          <label htmlFor="ask-ai-input" className="sr-only">Ask a question about air quality</label>
          <textarea
            id="ask-ai-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about air quality, health, precautions..."
            rows={1}
            disabled={streaming}
            className="flex-1 resize-none px-3 py-2.5 border border-gray-300 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-sky-500 disabled:opacity-60 max-h-32 overflow-y-auto"
            style={{ minHeight: "42px" }}
          />
          <button
            type="button"
            aria-label="Send question"
            onClick={() => sendMessage(input)}
            disabled={!input.trim() || streaming}
            className="w-10 h-10 bg-sky-600 text-white rounded-xl flex items-center justify-center hover:bg-sky-700 disabled:opacity-40 transition-colors flex-shrink-0"
          >
            {streaming ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : <Send className="w-4 h-4" aria-hidden="true" />}
          </button>
        </div>
        <p className="text-xs text-gray-600 mt-1.5">AI responses are for information only, not medical advice.</p>
      </div>
      <BottomNav />
    </div>
  );
}
