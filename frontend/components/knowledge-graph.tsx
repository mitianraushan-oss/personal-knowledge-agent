"use client";

import { useMemo, useState } from "react";
import type { GraphData, GraphNode } from "@/lib/types";

function initials(label: string) {
  return label.split(/\s+/).slice(0, 2).map((word) => word[0]).join("").toUpperCase();
}

export function KnowledgeGraph({ data }: { data: GraphData }) {
  const [zoom, setZoom] = useState(1);
  const [active, setActive] = useState<GraphNode | null>(null);
  const nodes = useMemo(() => {
    const groups = new Map<string, GraphNode[]>();
    data.nodes.forEach((node) => groups.set(node.type ?? node.kind ?? "concept", [...(groups.get(node.type ?? node.kind ?? "concept") ?? []), node]));
    return data.nodes.map((node) => {
      const cluster = [...groups.keys()].indexOf(node.type ?? node.kind ?? "concept");
      const groupIndex = groups.get(node.type ?? node.kind ?? "concept")?.findIndex((item) => item.id === node.id) ?? 0;
      const inGroup = groups.get(node.type ?? node.kind ?? "concept")?.length ?? 1;
      const clusterAngle = (cluster / Math.max(groups.size, 1)) * Math.PI * 2 - Math.PI / 2;
      const localAngle = (groupIndex / inGroup) * Math.PI * 1.5;
      const radius = cluster === 0 && data.nodes.length < 2 ? 0 : 155;
      return { ...node, x: 500 + Math.cos(clusterAngle) * radius + Math.cos(localAngle) * 105, y: 300 + Math.sin(clusterAngle) * radius + Math.sin(localAngle) * 85 };
    });
  }, [data]);
  const byId = useMemo(() => new Map(nodes.map((node) => [node.id, node])), [nodes]);
  const connected = active ? new Set(data.edges.filter((edge) => edge.source === active.id || edge.target === active.id).flatMap((edge) => [edge.source, edge.target])) : new Set<string>();
  return <div className="relative overflow-hidden rounded-2xl bg-[#14201a]">
    <div className="absolute left-4 top-4 z-10 rounded-xl bg-white/10 px-3 py-2 text-xs text-white/60 backdrop-blur">{data.nodes.length} concepts · {data.edges.length} relationships</div>
    <div className="absolute right-4 top-4 z-10 flex rounded-xl bg-white p-1 shadow"><button className="h-8 w-8 rounded-lg hover:bg-cream" aria-label="Zoom out" onClick={() => setZoom((value) => Math.max(.65, value - .15))}>−</button><button className="px-2 text-xs font-bold" onClick={() => setZoom(1)}>{Math.round(zoom * 100)}%</button><button className="h-8 w-8 rounded-lg hover:bg-cream" aria-label="Zoom in" onClick={() => setZoom((value) => Math.min(1.6, value + .15))}>+</button></div>
    <svg viewBox="0 0 1000 600" role="img" aria-label="Interactive visualization of knowledge relationships" className="h-[540px] w-full">
      <defs><pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#ffffff" opacity=".06" /></pattern><filter id="glow"><feGaussianBlur stdDeviation="3" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge></filter></defs>
      <rect width="100%" height="100%" fill="url(#grid)" />
      <g transform={`translate(${500 * (1 - zoom)} ${300 * (1 - zoom)}) scale(${zoom})`}>
        {data.edges.map((edge, index) => {
          const source = byId.get(edge.source); const target = byId.get(edge.target);
          if (!source || !target) return null;
          const highlighted = active && (edge.source === active.id || edge.target === active.id);
          return <line key={`${edge.source}-${edge.target}-${index}`} x1={source.x} y1={source.y} x2={target.x} y2={target.y} stroke={highlighted ? "#d8ff56" : "#6d8276"} strokeOpacity={active && !highlighted ? .08 : .45} strokeWidth={highlighted ? 2 : 1} />;
        })}
        {nodes.map((node) => {
          const isActive = active?.id === node.id;
          const muted = active && !connected.has(node.id);
          const radius = isActive ? 31 : 24 + Math.min(node.weight ?? 0, 8);
          return <g key={node.id} tabIndex={0} role="button" aria-label={`${node.label}, ${node.type ?? "concept"}`} onMouseEnter={() => setActive(node)} onMouseLeave={() => setActive(null)} onFocus={() => setActive(node)} onBlur={() => setActive(null)} onClick={() => setActive(isActive ? null : node)} className="cursor-pointer outline-none" opacity={muted ? .25 : 1}>
            <circle cx={node.x} cy={node.y} r={radius + 7} fill={isActive ? "#d8ff56" : "transparent"} opacity=".15" />
            <circle cx={node.x} cy={node.y} r={radius} fill={isActive ? "#d8ff56" : (node.type ?? node.kind) === "document" ? "#f1b55b" : "#4f9a76"} stroke="#ffffff" strokeOpacity=".25" filter={isActive ? "url(#glow)" : undefined} />
            <text x={node.x} y={node.y + 4} textAnchor="middle" fill={isActive ? "#17211b" : "#fff"} fontSize="10" fontWeight="700">{initials(node.label)}</text>
            <text x={node.x} y={node.y + radius + 19} textAnchor="middle" fill="#fff" fontSize="11" fontWeight="500">{node.label.length > 21 ? `${node.label.slice(0, 20)}…` : node.label}</text>
          </g>;
        })}
      </g>
    </svg>
    {active && <div className="absolute bottom-4 left-4 right-4 rounded-xl border border-white/10 bg-ink/90 p-4 text-white backdrop-blur md:left-auto md:w-72"><p className="text-xs font-bold uppercase tracking-widest text-accent">{active.type ?? active.kind ?? "Concept"}</p><h3 className="mt-1 font-semibold">{active.label}</h3><p className="mt-1 text-xs text-white/50">{data.edges.filter((edge) => edge.source === active.id || edge.target === active.id).length} direct relationships</p></div>}
  </div>;
}
