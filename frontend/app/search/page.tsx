"use client";

import { FormEvent, useEffect, useState } from "react";
import { FileText, Search, SlidersHorizontal } from "lucide-react";
import { EmptyState, ErrorState, Loading, PageHeader } from "@/components/ui";
import { api, getList } from "@/lib/api";
import { useBrowserValue } from "@/lib/use-browser-value";
import type { SearchResult } from "@/lib/types";

type SearchOutcome = { key: string; results: SearchResult[]; error: string };

export default function SearchPage() {
  const initialQuery = useBrowserValue(() => new URLSearchParams(window.location.search).get("q") ?? "", "");
  const [draftQuery, setQuery] = useState<string>();
  const [submittedQuery, setSubmitted] = useState<string>();
  const query = draftQuery ?? initialQuery;
  const submitted = submittedQuery ?? initialQuery;
  const [limit, setLimit] = useState(10);
  const [outcome, setOutcome] = useState<SearchOutcome>();
  const key = `${limit}:${submitted}`;
  const loading = !!submitted && outcome?.key !== key;
  const results = outcome?.key === key ? outcome.results : [];
  const error = outcome?.key === key ? outcome.error : "";

  useEffect(() => {
    if (!submitted) return;
    const controller = new AbortController();
    api<SearchResult[] | { results: SearchResult[] }>("/search", {
      method: "POST",
      signal: controller.signal,
      body: JSON.stringify({ query: submitted, limit, hybrid: true })
    })
      .then((data) => setOutcome({ key: `${limit}:${submitted}`, results: getList(data), error: "" }))
      .catch((cause) => { if (cause.name !== "AbortError") setOutcome({ key: `${limit}:${submitted}`, results: [], error: cause.message }); });
    return () => controller.abort();
  }, [submitted, limit]);
  function submit(event: FormEvent) { event.preventDefault(); setSubmitted(query.trim()); window.history.replaceState(null, "", `?q=${encodeURIComponent(query.trim())}`); }
  return <>
    <PageHeader eyebrow="Semantic search" title="Find the right thought" description="Search by meaning, not just keywords. Results are ranked against your indexed personal knowledge." />
    <form onSubmit={submit} className="card mb-6 flex flex-col gap-3 p-4 md:flex-row">
      <label className="relative flex-1"><Search className="absolute left-4 top-3.5 text-ink/40" size={19} /><input autoFocus className="input h-12 pl-12" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search notes, decisions, documents…" /></label>
      <label className="flex items-center gap-2 rounded-xl border border-ink/15 px-3 text-xs text-ink/60"><SlidersHorizontal size={15} />Results<select className="bg-transparent font-bold text-ink outline-none" value={limit} onChange={(event) => setLimit(Number(event.target.value))}><option>5</option><option>10</option><option>20</option></select></label>
      <button className="button-primary px-6" disabled={!query.trim()}>Search</button>
    </form>
    {loading ? <Loading label="Searching across your knowledge…" /> : error ? <ErrorState message={error} /> : !submitted ? <EmptyState title="Search across everything" description="Enter a concept, question, or phrase. Semantic search understands context and returns the most relevant passages." /> : !results.length ? <EmptyState title={`No results for “${submitted}”`} description="Try broadening your query or make sure relevant documents have finished indexing." /> :
      <div className="space-y-3">
        <p className="text-xs font-semibold uppercase tracking-widest text-ink/40">{results.length} relevant results</p>
        {results.map((result, index) => <article className="card p-5 transition hover:border-forest/30" key={result.id ?? result.document_id ?? `${index}-${result.title}`}>
          <div className="flex items-start gap-4"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-cream text-forest"><FileText size={18} /></span><div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-semibold">{result.title || "Matched document passage"}</h2>{typeof result.score === "number" && <span className="rounded-full bg-accent px-2 py-1 text-[10px] font-bold">{Math.round(result.score * (result.score <= 1 ? 100 : 1))}% match</span>}</div>
            <p className="mt-2 text-sm leading-6 text-ink/60">{result.snippet ?? result.excerpt ?? result.text}</p>
            <div className="mt-3 flex flex-wrap gap-3 text-xs text-ink/40"><span>{result.source || result.type || "Personal knowledge"}</span>{result.document_id && <a className="font-semibold text-forest hover:underline" href={`/documents?document=${result.document_id}`}>View document</a>}</div>
          </div></div>
        </article>)}
      </div>}
  </>;
}
