"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { ArrowUp, BookOpen, Copy, FileText, LoaderCircle, RotateCcw, Square } from "lucide-react";
import { CitationBadge, PageHeader } from "@/components/ui";
import { auth, streamChat } from "@/lib/api";
import type { ChatMessage, Citation } from "@/lib/types";

const suggestions = [
  "Summarize what I learned this week",
  "What decisions did I make recently?",
  "Find connections across my notes"
];

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sessionId, setSessionId] = useState<string>();
  const [tokenMissing, setTokenMissing] = useState(false);
  const showCitations = useRef(true);
  const streamResponses = useRef(true);
  const endRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController>();

  useEffect(() => {
    setTokenMissing(!auth.getToken());
    showCitations.current = localStorage.getItem("pka_citations") !== "false";
    streamResponses.current = localStorage.getItem("pka_streaming") !== "false";
  }, []);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, busy]);

  async function ask(value = input) {
    const question = value.trim();
    if (!question || busy) return;
    setError("");
    setInput("");
    const answerId = crypto.randomUUID();
    setMessages((old) => [...old, { id: crypto.randomUUID(), role: "user", content: question }, { id: answerId, role: "assistant", content: "", citations: [] }]);
    setBusy(true);
    abortRef.current = new AbortController();
    let buffered = "";
    try {
      await streamChat(
        question,
        (text) => {
          if (streamResponses.current) {
            setMessages((old) => old.map((item) => item.id === answerId ? { ...item, content: item.content + text } : item));
          } else {
            buffered += text;
          }
        },
        (citations: Citation[], newSessionId) => {
          if (newSessionId) setSessionId(newSessionId);
          setMessages((old) => old.map((item) => item.id === answerId ? { ...item, citations: showCitations.current ? citations : [] } : item));
        },
        { signal: abortRef.current.signal, sessionId }
      );
      if (buffered) setMessages((old) => old.map((item) => item.id === answerId ? { ...item, content: buffered } : item));
      setMessages((old) => old.map((item) => item.id === answerId && !item.content ? { ...item, content: "The agent returned no text. Try a more specific question." } : item));
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") return;
      const message = cause instanceof Error ? cause.message : "Could not send your message";
      setError(message);
      setMessages((old) => old.filter((item) => item.id !== answerId));
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void ask();
  }

  return <div className="mx-auto max-w-5xl">
    <PageHeader eyebrow="Ask your knowledge" title="What can we discover?" description="Ask questions and get grounded answers from your personal documents, notes, and connected sources."
      action={messages.length ? <button className="button-secondary" onClick={() => { setMessages([]); setSessionId(undefined); }}><RotateCcw size={16} />New chat</button> : undefined} />
    {tokenMissing && <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">No access token is configured. Public agents may still work; otherwise add your token in <a href="/settings" className="font-bold underline">Settings</a>.</div>}
    <section className="card flex min-h-[65vh] flex-col overflow-hidden">
      <div className="flex-1 p-5 md:p-8">
        {!messages.length && <div className="mx-auto flex max-w-2xl flex-col items-center py-10 text-center">
          <span className="mb-6 grid h-16 w-16 place-items-center rounded-2xl bg-accent"><BookOpen size={30} /></span>
          <h2 className="text-xl font-bold">Your knowledge, in conversation</h2>
          <p className="mt-3 text-sm leading-6 text-ink/50">Start with a question. The agent will search your indexed knowledge and cite the evidence behind every answer.</p>
          <div className="mt-8 grid w-full gap-3 md:grid-cols-3">{suggestions.map((item) => <button key={item} onClick={() => void ask(item)} className="rounded-xl border border-ink/10 bg-cream p-4 text-left text-sm font-medium hover:border-forest/40 hover:bg-white">{item}</button>)}</div>
        </div>}
        <div className="mx-auto max-w-3xl space-y-7">
          {messages.map((message) => <article key={message.id} className={`flex gap-3 ${message.role === "user" ? "justify-end" : ""}`}>
            {message.role === "assistant" && <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-ink text-accent"><BookOpen size={15} /></span>}
            <div className={message.role === "user" ? "max-w-[85%] rounded-2xl rounded-br-sm bg-ink px-5 py-3 text-sm leading-6 text-white" : "max-w-[90%] flex-1"}>
              <p className="whitespace-pre-wrap text-sm leading-7">{message.content}{busy && message.role === "assistant" && message.content === "" && <LoaderCircle className="animate-spin text-forest" size={18} />}</p>
              {!!message.citations?.length && showCitations.current && <div className="mt-5 border-t border-ink/10 pt-4">
                <p className="mb-3 text-xs font-bold uppercase tracking-widest text-ink/40">Sources</p>
                <div className="grid gap-2">{message.citations.map((citation, index) => <div key={`${citation.id ?? citation.document_id ?? citation.title}-${index}`} className="flex items-start gap-2 rounded-xl bg-cream p-3 text-sm">
                  <CitationBadge index={index + 1} /><span><strong className="block text-xs">{citation.title}</strong>{(citation.snippet ?? citation.excerpt) && <span className="mt-1 block line-clamp-2 text-xs text-ink/50">{citation.snippet ?? citation.excerpt}</span>}</span>
                </div>)}</div>
              </div>}
              {message.role === "assistant" && message.content && <button aria-label="Copy answer" className="mt-3 text-ink/40 hover:text-ink" onClick={() => void navigator.clipboard.writeText(message.content)}><Copy size={14} /></button>}
            </div>
          </article>)}
          <div ref={endRef} />
        </div>
      </div>
      {error && <div className="mx-5 mb-3 rounded-xl bg-red-50 p-3 text-sm text-red-700 md:mx-8">{error}</div>}
      <form onSubmit={submit} className="border-t border-ink/10 bg-cream/60 p-4 md:p-5">
        <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-ink/15 bg-white p-2 shadow-sm focus-within:border-forest">
          <textarea aria-label="Ask a question" value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void ask(); } }} rows={1} className="max-h-36 min-h-11 flex-1 resize-none bg-transparent px-3 py-3 text-sm outline-none" placeholder="Ask anything about your knowledge…" />
          {busy ? <button type="button" aria-label="Stop generating" className="grid h-11 w-11 place-items-center rounded-xl bg-ink text-white" onClick={() => abortRef.current?.abort()}><Square size={15} fill="currentColor" /></button> : <button aria-label="Send message" disabled={!input.trim()} className="grid h-11 w-11 place-items-center rounded-xl bg-accent text-ink disabled:opacity-40"><ArrowUp size={18} /></button>}
        </div>
        <p className="mt-2 flex items-center justify-center gap-1 text-[11px] text-ink/35"><FileText size={11} /> Responses cite your connected knowledge</p>
      </form>
    </section>
  </div>;
}
