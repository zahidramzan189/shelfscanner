"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Bot, Plus, Send, Square, Trash2 } from "lucide-react";
import clsx from "clsx";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/hooks/useApi";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Badge } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { Markdown } from "@/features/assistant/Markdown";
import { streamChat } from "@/features/assistant/stream";
import { relativeTime } from "@/lib/format";

interface Msg { id: string; role: "user" | "assistant"; content: string; sources?: { id: string; title: string }[]; pending?: boolean }
interface Conv { id: string; title: string; updated_at: string; message_count: number }

const SUGGESTIONS = [
  "Find science fiction about artificial intelligence and consciousness",
  "Compare Pride and Prejudice and Emma",
  "What should I read after Dune?",
  "Short classics I could finish in a weekend",
];

export default function AssistantPage() {
  const { user } = useAuth();
  const toast = useToast();
  const status = useApi<{ mode: "rag" | "retrieval_only"; provider: string; model: string | null }>(user?.email_verified ? "/assistant/status" : null);
  const convs = useApi<Conv[]>(user?.email_verified ? "/assistant/conversations" : null);
  const [convId, setConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" }), [messages]);

  async function open(id: string) {
    try {
      const c = await api<{ id: string; messages: { id: string; role: "user" | "assistant"; content: string; sources: { id: string; title: string }[] }[] }>(`/assistant/conversations/${id}`);
      setConvId(c.id);
      setMessages(c.messages);
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  }

  async function send(text: string) {
    const msg = text.trim();
    if (!msg || streaming) return;
    setInput("");
    const aid = `a-${Date.now()}`;
    setMessages((m) => [...m, { id: `u-${Date.now()}`, role: "user", content: msg }, { id: aid, role: "assistant", content: "", pending: true }]);
    setStreaming(true);
    abort.current = new AbortController();
    const patch = (fn: (m: Msg) => Msg) => setMessages((all) => all.map((m) => (m.id === aid ? fn(m) : m)));
    try {
      for await (const ev of streamChat(msg, convId, abort.current.signal)) {
        if (ev.type === "meta") {
          setConvId(ev.conversation_id);
          patch((m) => ({ ...m, sources: ev.sources }));
        } else if (ev.type === "delta") patch((m) => ({ ...m, content: m.content + ev.text }));
        else if (ev.type === "error") toast(ev.message, "error");
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        patch((m) => ({ ...m, content: m.content || errorMessage(e) }));
      }
    } finally {
      patch((m) => ({ ...m, pending: false }));
      setStreaming(false);
      void convs.reload();
    }
  }

  if (user && !user.email_verified)
    return (
      <div className="max-w-lg">
        <h1 className="text-3xl">Book assistant</h1>
        <p className="mt-3 text-charcoal-400">Verify your email to use the assistant.</p>
        <ButtonLink href="/settings/security" variant="secondary" className="mt-6">
          Security settings
        </ButtonLink>
      </div>
    );

  return (
    <div className="grid h-[calc(100vh-10rem)] gap-6 lg:grid-cols-[240px_1fr]">
      <aside className="hidden flex-col lg:flex">
        <Button variant="secondary" onClick={() => { setConvId(null); setMessages([]); }}>
          <Plus className="h-4 w-4" aria-hidden /> New conversation
        </Button>
        <ul className="mt-4 flex-1 space-y-1 overflow-y-auto" aria-label="Conversations">
          {convs.data?.map((c) => (
            <li key={c.id} className="group flex items-center">
              <button onClick={() => open(c.id)} className={clsx("min-w-0 flex-1 rounded-lg px-3 py-2 text-left text-sm", c.id === convId ? "bg-paper-200 text-ink" : "text-charcoal hover:bg-paper-200/60")}>
                <span className="block truncate">{c.title}</span>
                <span className="text-xs text-charcoal-400">{relativeTime(c.updated_at)}</span>
              </button>
              <button
                aria-label={`Delete conversation ${c.title}`}
                className="p-2 text-charcoal-400 opacity-0 hover:text-danger focus:opacity-100 group-hover:opacity-100"
                onClick={async () => {
                  await api(`/assistant/conversations/${c.id}`, { method: "DELETE" });
                  if (c.id === convId) { setConvId(null); setMessages([]); }
                  void convs.reload();
                }}
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <section className="flex min-h-0 flex-col rounded-2xl border border-paper-200 bg-white">
        <header className="flex items-center justify-between border-b border-paper-200 px-5 py-3">
          <h1 className="flex items-center gap-2 font-serif text-lg">
            <Bot className="h-5 w-5 text-brass" aria-hidden /> Book assistant
          </h1>
          {status.data && (status.data.mode === "rag" ? <Badge tone="ai">Answers grounded in the catalog</Badge> : <Badge tone="warn">AI model not configured: showing catalog matches only</Badge>)}
        </header>
        <div className="flex-1 overflow-y-auto px-5 py-6" aria-live="polite">
          {messages.length === 0 ? (
            <div className="mx-auto max-w-lg text-center">
              <p className="font-serif text-2xl text-ink">Ask about books in the catalog</p>
              <p className="mt-2 text-sm text-charcoal-400">Answers only use the catalog&apos;s records and list the books they draw on. The assistant hasn&apos;t read the books themselves.</p>
              <div className="mt-6 grid gap-2 sm:grid-cols-2">
                {SUGGESTIONS.map((s) => (
                  <button key={s} onClick={() => send(s)} className="rounded-xl border border-paper-200 px-4 py-3 text-left text-sm text-charcoal hover:border-cloth">
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-2xl space-y-6">
              {messages.map((m) => (
                <div key={m.id} className={m.role === "user" ? "flex justify-end" : ""}>
                  {m.role === "user" ? (
                    <p className="max-w-[85%] rounded-2xl rounded-br-md bg-ink px-4 py-2.5 text-[15px] text-white">{m.content}</p>
                  ) : (
                    <div className="text-[15px] leading-relaxed text-charcoal">
                      {m.content ? <Markdown text={m.content} /> : m.pending ? <span className="inline-flex gap-1" aria-label="Thinking"><span className="h-2 w-2 animate-bounce rounded-full bg-brass" /><span className="h-2 w-2 animate-bounce rounded-full bg-brass [animation-delay:120ms]" /><span className="h-2 w-2 animate-bounce rounded-full bg-brass [animation-delay:240ms]" /></span> : null}
                      {!!m.sources?.length && !m.pending && (
                        <div className="mt-3 flex flex-wrap gap-2 text-xs">
                          <span className="text-charcoal-400">Sources:</span>
                          {m.sources.map((s) => (
                            <Link key={s.id} href={`/books/${s.id}`} className="rounded-full bg-paper-200 px-2.5 py-0.5 text-charcoal hover:bg-cloth-100">
                              {s.title}
                            </Link>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}
              <div ref={bottom} />
            </div>
          )}
        </div>
        <form
          className="flex gap-2 border-t border-paper-200 p-3"
          onSubmit={(e) => {
            e.preventDefault();
            void send(input);
          }}
        >
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void send(input);
              }
            }}
            rows={1}
            maxLength={2000}
            placeholder="Ask about a book, an author or a theme"
            aria-label="Message"
            className="field-input max-h-40 min-h-[44px] flex-1 resize-none"
          />
          {streaming ? (
            <Button variant="secondary" onClick={() => abort.current?.abort()} aria-label="Stop generating">
              <Square className="h-4 w-4" />
            </Button>
          ) : (
            <Button type="submit" disabled={!input.trim()} aria-label="Send message">
              <Send className="h-4 w-4" />
            </Button>
          )}
        </form>
      </section>
    </div>
  );
}
