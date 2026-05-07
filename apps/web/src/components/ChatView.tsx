"use client";
import { useRef, useState } from "react";
import { api } from "@/lib/api";
import { streamSseFromPost } from "@/lib/sse";
import type { Citation } from "@/lib/types";
import { AnswerWithCitations } from "./AnswerWithCitations";
import { CitationDrawer } from "./CitationDrawer";

type Turn = {
  id: string;
  question: string;
  answer: string;
  citations: Citation[];
  done: boolean;
  error?: string;
};

export function ChatView() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [chatId, setChatId] = useState<string | null>(null);
  const [drawer, setDrawer] = useState<Citation | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  async function send() {
    const q = input.trim();
    if (!q) return;
    const id = crypto.randomUUID();
    setTurns((t) => [...t, { id, question: q, answer: "", citations: [], done: false }]);
    setInput("");
    abortRef.current?.abort();
    const ac = new AbortController();
    abortRef.current = ac;

    try {
      await streamSseFromPost(
        `${api.base}/chat`,
        { message: q, chat_id: chatId },
        (event, data) => {
          const payload = JSON.parse(data);
          if (event === "chat") setChatId(payload.chat_id);
          else if (event === "token") {
            setTurns((t) =>
              t.map((x) => (x.id === id ? { ...x, answer: x.answer + (payload.text ?? "") } : x)),
            );
          } else if (event === "citations") {
            setTurns((t) =>
              t.map((x) => (x.id === id ? { ...x, citations: payload.citations } : x)),
            );
          } else if (event === "done") {
            setTurns((t) => t.map((x) => (x.id === id ? { ...x, done: true } : x)));
          } else if (event === "error") {
            setTurns((t) =>
              t.map((x) => (x.id === id ? { ...x, done: true, error: payload.error } : x)),
            );
          }
        },
        ac.signal,
      );
    } catch (e) {
      if ((e as DOMException).name !== "AbortError") {
        setTurns((t) =>
          t.map((x) => (x.id === id ? { ...x, done: true, error: String(e) } : x)),
        );
      }
    }
  }

  return (
    <div className="flex h-[calc(100vh-0px)]">
      <section className="flex-1 flex flex-col">
        <div className="flex-1 overflow-auto p-6 space-y-6">
          {turns.length === 0 && (
            <p className="text-sm text-muted text-center mt-20">Ask anything about your indexed documents.</p>
          )}
          {turns.map((t) => (
            <article key={t.id} className="space-y-3">
              <div className="rounded bg-panel border border-border px-4 py-2 text-sm">
                <div className="text-muted text-xs mb-1">You</div>
                <div dir="auto">{t.question}</div>
              </div>
              <div className="rounded bg-panel border border-border px-4 py-3">
                <div className="text-muted text-xs mb-2">Assistant</div>
                {t.error ? (
                  <p className="text-sm text-red-400">{t.error}</p>
                ) : (
                  <AnswerWithCitations
                    text={t.answer || (t.done ? "" : "…")}
                    citations={t.citations}
                    onSelect={setDrawer}
                  />
                )}
              </div>
            </article>
          ))}
        </div>
        <div className="border-t border-border bg-panel p-3">
          <form
            onSubmit={(e) => { e.preventDefault(); void send(); }}
            className="flex gap-2 max-w-3xl mx-auto"
          >
            <input
              dir="auto"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask…"
              className="flex-1 bg-bg border border-border rounded px-3 py-2 text-sm"
            />
            <button type="submit" className="px-3 py-2 rounded bg-accent/20 hover:bg-accent/30 text-sm">
              Send
            </button>
          </form>
        </div>
      </section>
      <CitationDrawer citation={drawer} onClose={() => setDrawer(null)} />
    </div>
  );
}
