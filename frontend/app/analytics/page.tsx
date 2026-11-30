"use client";

import { Activity, FileStack, GitFork, Network, RefreshCw } from "lucide-react";
import { EmptyState, ErrorState, Loading, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import type { Analytics } from "@/lib/types";

function number(value: unknown) { return typeof value === "number" ? new Intl.NumberFormat("en", { notation: "compact" }).format(value) : "0"; }

export default function AnalyticsPage() {
  const { data, error, loading, refresh } = useApi<Analytics>(async () => api("/analytics"));
  const cards = [
    { label: "Documents", value: data?.documents, icon: FileStack },
    { label: "Extracted entities", value: data?.entities, icon: Network },
    { label: "Relationships", value: data?.relations, icon: GitFork },
    { label: "Successful ingests", value: data?.successful_ingests, icon: RefreshCw }
  ];
  const activity = data?.activity ?? [];
  const max = Math.max(...activity.map((item) => item.queries ?? item.value ?? 0), 1);
  const top = data?.top_documents ?? [];
  const hasData = data && (cards.some((card) => Number(card.value ?? 0) > 0) || Number(data.chunks ?? 0) > 0 || Number(data.sources ?? 0) > 0);
  return <>
    <PageHeader eyebrow="Workspace insights" title="Analytics" description="Understand how your personal knowledge is growing and where you turn most often for answers."
      action={<button className="button-secondary" onClick={() => void refresh()}><Activity size={16} />Refresh</button>} />
    {loading ? <Loading label="Calculating workspace metrics…" /> : error ? <ErrorState message={error} retry={() => void refresh()} /> : !hasData ? <EmptyState title="Insights are on their way" description="Start adding documents and asking questions. Your usage analytics will appear here." /> : <>
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{cards.map(({ label, value, icon: Icon }) => <article className="card p-5" key={label}><div className="flex items-center justify-between"><p className="text-xs font-semibold text-ink/45">{label}</p><span className="grid h-9 w-9 place-items-center rounded-xl bg-cream text-forest"><Icon size={17} /></span></div><p className="mt-5 text-3xl font-bold tracking-tight">{number(value)}</p></article>)}</div>
      <div className="grid gap-6 xl:grid-cols-[1.65fr_1fr]">
        <section className="card p-6"><div className="mb-8 flex items-center justify-between"><div><h2 className="font-semibold">Knowledge activity</h2><p className="mt-1 text-xs text-ink/40">Queries and interactions over time</p></div><span className="flex items-center gap-1.5 text-xs text-ink/40"><span className="h-2 w-2 rounded-full bg-forest" />Questions</span></div>
          {activity.length ? <div className="flex h-60 items-end gap-2 border-b border-ink/10 px-1">{activity.map((item, index) => { const value = item.queries ?? item.value ?? 0; return <div key={`${item.date}-${index}`} className="group relative flex h-full flex-1 items-end justify-center"><div className="w-full max-w-10 rounded-t-md bg-forest/80 transition group-hover:bg-accent" style={{ height: `${Math.max((value / max) * 100, 3)}%` }} /><span className="absolute -top-6 hidden rounded bg-ink px-2 py-1 text-[10px] text-white group-hover:block">{value}</span><span className="absolute top-full mt-2 hidden text-[10px] text-ink/40 sm:block">{new Date(item.date).toLocaleDateString("en", { month: "short", day: "numeric" })}</span></div>; })}</div> : <div className="grid h-52 place-items-center text-center"><p className="text-sm text-ink/40">The backend currently exposes aggregate metrics.<br />Timeline history is available in the Timeline view.</p><a href="/timeline" className="mt-3 text-xs font-bold text-forest underline">Open timeline</a></div>}
        </section>
        <section className="card p-6"><h2 className="font-semibold">Most referenced</h2><p className="mt-1 text-xs text-ink/40">Documents used to ground answers</p><div className="mt-7 space-y-5">{top.length ? top.map((item) => <div key={item.name}><div className="mb-2 flex items-center justify-between gap-3"><span className="truncate text-sm font-medium">{item.name}</span><span className="text-xs text-ink/40">{item.queries}</span></div><div className="h-1.5 rounded-full bg-cream"><div className="h-full rounded-full bg-forest" style={{ width: `${Math.max((item.queries / Math.max(...top.map((entry) => entry.queries), 1)) * 100, 4)}%` }} /></div></div>) : <p className="py-16 text-center text-sm text-ink/40">Citation rankings will appear as you chat.</p>}</div></section>
      </div>
      <section className="card mt-6 grid gap-6 p-6 sm:grid-cols-3"><div><p className="text-xs text-ink/40">Indexed passages</p><p className="mt-2 text-xl font-bold">{number(data?.chunks)}</p></div><div><p className="text-xs text-ink/40">Connected sources</p><p className="mt-2 text-xl font-bold">{number(data?.sources)}</p></div><div><p className="text-xs text-ink/40">Average entities / document</p><p className="mt-2 text-xl font-bold">{data?.documents ? ((data.entities ?? 0) / data.documents).toFixed(1) : "—"}</p></div></section>
    </>}
  </>;
}
