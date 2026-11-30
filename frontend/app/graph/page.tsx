"use client";

import { KnowledgeGraph } from "@/components/knowledge-graph";
import { EmptyState, ErrorState, Loading, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import type { GraphData } from "@/lib/types";

export default function GraphPage() {
  const { data, error, loading, refresh } = useApi<GraphData>(async () => api("/graph"));
  return <>
    <PageHeader eyebrow="Connected knowledge" title="Knowledge graph" description="Explore the people, ideas, documents, and decisions connected across your knowledge."
      action={<button className="button-secondary" onClick={() => void refresh()}>Refresh graph</button>} />
    {loading ? <Loading label="Mapping relationships…" /> : error ? <ErrorState message={error} retry={() => void refresh()} /> : !data?.nodes.length ? <EmptyState title="No connections yet" description="As you add documents and the agent extracts entities, their relationships will appear here." /> : <KnowledgeGraph data={data} />}
    {data?.nodes.length ? <div className="mt-5 flex flex-wrap items-center gap-6 text-xs text-ink/50"><span className="flex items-center gap-2"><i className="h-3 w-3 rounded-full bg-[#4f9a76]" />Concepts</span><span className="flex items-center gap-2"><i className="h-3 w-3 rounded-full bg-[#f1b55b]" />Documents</span><span>Hover, focus, or select a node to inspect its connections.</span></div> : null}
  </>;
}
