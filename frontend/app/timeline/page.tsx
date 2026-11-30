"use client";

import { useMemo, useState } from "react";
import { CalendarDays, FileText, Filter, MessageSquare, Sparkles } from "lucide-react";
import { EmptyState, ErrorState, Loading, PageHeader } from "@/components/ui";
import { api, formatDate, getList } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import type { TimelineEvent } from "@/lib/types";

function iconFor(type?: string) {
  if (/question|chat/i.test(type ?? "")) return MessageSquare;
  if (/document|upload/i.test(type ?? "")) return FileText;
  if (/insight|decision/i.test(type ?? "")) return Sparkles;
  return CalendarDays;
}

export default function TimelinePage() {
  const { data: payload, error, loading, refresh } = useApi<TimelineEvent[] | { items: TimelineEvent[] }>(async () => api("/timeline"));
  const [type, setType] = useState("all");
  const events = useMemo(() => payload ? getList(payload).sort((a, b) => new Date(b.timestamp ?? b.date ?? 0).getTime() - new Date(a.timestamp ?? a.date ?? 0).getTime()) : [], [payload]);
  const visible = events.filter((event) => type === "all" || event.type === type);
  const types = [...new Set(events.map((event) => event.type).filter(Boolean))] as string[];
  return <>
    <PageHeader eyebrow="Knowledge history" title="Timeline" description="Follow the story of your knowledge: documents added, questions explored, insights discovered, and decisions captured."
      action={<label className="button-secondary"><Filter size={15} /> <span className="sr-only">Event type</span><select aria-label="Filter event type" className="bg-transparent outline-none" value={type} onChange={(event) => setType(event.target.value)}><option value="all">All activity</option>{types.map((item) => <option key={item}>{item}</option>)}</select></label>} />
    {loading ? <Loading label="Reconstructing your timeline…" /> : error ? <ErrorState message={error} retry={() => void refresh()} /> : !events.length ? <EmptyState title="Your story starts here" description="Timeline events appear as you add knowledge, ask questions, and capture insights." /> : !visible.length ? <EmptyState title="No matching activity" description="Choose a different event type to see more of your history." /> :
      <div className="relative mx-auto max-w-4xl pb-10">
        <div className="absolute bottom-0 left-5 top-0 w-px bg-ink/10 md:left-1/2" />
        {visible.map((event, index) => {
          const Icon = iconFor(event.type);
          return <article key={event.id} className={`relative mb-7 flex md:mb-10 ${index % 2 ? "md:justify-end" : "md:justify-start"}`}>
            <span className="absolute left-1.5 top-5 z-10 grid h-8 w-8 place-items-center rounded-full border-4 border-cream bg-accent text-forest md:left-1/2 md:-translate-x-1/2"><Icon size={13} /></span>
            <div className={`card ml-14 w-full p-5 md:ml-0 md:w-[calc(50%-2.25rem)] ${index % 2 ? "md:ml-9" : "md:mr-9"}`}>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><span className="rounded-full bg-cream px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-forest">{event.type || "Activity"}</span><time className="text-xs text-ink/40">{formatDate(event.timestamp ?? event.date)}</time></div>
              <h2 className="font-semibold">{event.title}</h2>{(event.description ?? event.preview) && <p className="mt-2 text-sm leading-6 text-ink/55">{event.description ?? event.preview}</p>}
              {event.document_id && <a href={`/documents?document=${event.document_id}`} className="mt-4 inline-flex items-center gap-1.5 text-xs font-bold text-forest hover:underline"><FileText size={13} />Open document</a>}
            </div>
          </article>;
        })}
      </div>}
  </>;
}
