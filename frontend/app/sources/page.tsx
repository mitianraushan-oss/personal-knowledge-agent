"use client";

import { FormEvent, useState } from "react";
import { Cloud, Database, Link2, Plus, RefreshCw, Trash2, X } from "lucide-react";
import { EmptyState, ErrorState, Loading, PageHeader, StatusBadge } from "@/components/ui";
import { api, formatDate, getList } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import type { DataSource } from "@/lib/types";

const templates = [
  { type: "local", label: "Local folder", description: "Index files from a local directory." },
  { type: "download", label: "Web download", description: "Index a file from a public URL." },
  { type: "github", label: "GitHub", description: "Index repositories and source files." },
  { type: "onedrive", label: "OneDrive", description: "Index documents from Microsoft OneDrive." },
  { type: "outlook_mail", label: "Outlook mail", description: "Index your latest 200 Outlook emails." },
  { type: "outlook_calendar", label: "Outlook calendar", description: "Index your next 200 calendar events." }
];
const MICROSOFT_TYPES = new Set(["onedrive", "outlook_mail", "outlook_calendar"]);

export default function SourcesPage() {
  const { data: payload, error, loading, refresh } = useApi<DataSource[] | { items: DataSource[] }>(async () => api("/sources"));
  const sources = payload ? getList(payload) : [];
  const [show, setShow] = useState(false);
  const [type, setType] = useState("local");
  const [name, setName] = useState("");
  const [location, setLocation] = useState("");
  const [working, setWorking] = useState("");
  const [actionError, setActionError] = useState("");

  async function action(path: string, method: string, body?: unknown) {
    setActionError(""); setWorking(path);
    try { await api(path, { method, body: body ? JSON.stringify(body) : undefined }); await refresh(); }
    catch (cause) { setActionError(cause instanceof Error ? cause.message : "Request failed"); }
    finally { setWorking(""); }
  }
  async function create(event: FormEvent) {
    event.preventDefault(); setActionError(""); setWorking("create");
    try {
      const isMicrosoft = MICROSOFT_TYPES.has(type);
      const mailbox = location.trim() || "me";
      await api("/sources", { method: "POST", body: JSON.stringify({ name, kind: type, uri: isMicrosoft ? mailbox : location, config: isMicrosoft ? { user_id: mailbox } : {} }) });
      setShow(false); setName(""); setLocation(""); await refresh();
    } catch (cause) { setActionError(cause instanceof Error ? cause.message : "Could not connect source"); }
    finally { setWorking(""); }
  }
  return <>
    <PageHeader eyebrow="Connected inputs" title="Data sources" description="Connect the places your knowledge lives. Sources are synced and indexed automatically."
      action={<button className="button-primary" onClick={() => setShow(true)}><Plus size={17} />Add source</button>} />
    {actionError && <div className="mb-5 flex items-start justify-between rounded-xl bg-red-50 p-4 text-sm text-red-700"><span>{actionError}</span><button onClick={() => setActionError("")}><X size={15} /></button></div>}
    {show && <form className="card mb-7 p-6" onSubmit={create}>
      <div className="mb-5 flex items-center justify-between"><div><h2 className="font-semibold">Connect a data source</h2><p className="mt-1 text-xs text-ink/45">Connector credentials are configured securely in the backend environment.</p></div><button type="button" onClick={() => setShow(false)}><X size={18} /></button></div>
      <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{templates.map((item) => <button type="button" key={item.type} onClick={() => setType(item.type)} className={`rounded-xl border p-4 text-left ${type === item.type ? "border-forest bg-accent/20" : "border-ink/10"}`}><Link2 size={16} className="mb-3 text-forest" /><strong className="block text-sm">{item.label}</strong><span className="mt-1 block text-xs leading-5 text-ink/45">{item.description}</span></button>)}</div>
      <div className="grid gap-4 md:grid-cols-2"><label className="text-xs font-semibold">Source name<input required className="input mt-2" placeholder="e.g. Engineering notes" value={name} onChange={(event) => setName(event.target.value)} /></label><label className="text-xs font-semibold">{MICROSOFT_TYPES.has(type) ? "Mailbox (leave blank for your own account)" : "URL, path, or repository"}<input required={!MICROSOFT_TYPES.has(type)} className="input mt-2" placeholder={MICROSOFT_TYPES.has(type) ? "me or you@company.com" : type === "local" ? "/path/to/knowledge" : "https://…"} value={location} onChange={(event) => setLocation(event.target.value)} /></label></div>
      <div className="mt-5 flex justify-end gap-3"><button type="button" className="button-secondary" onClick={() => setShow(false)}>Cancel</button><button className="button-primary" disabled={working === "create"}>{working === "create" ? "Connecting…" : "Connect source"}</button></div>
    </form>}
    {loading ? <Loading /> : error ? <ErrorState message={error} retry={() => void refresh()} /> : !sources.length ? <EmptyState title="No sources connected" description="Connect a folder, web page, or service to keep your agent supplied with fresh knowledge." action={<button className="button-primary" onClick={() => setShow(true)}>Connect a source</button>} /> :
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{sources.map((source) => <article className="card p-5" key={source.id}>
        <div className="flex items-start justify-between"><span className="grid h-11 w-11 place-items-center rounded-xl bg-cream text-forest">{(source.type ?? source.kind) === "download" ? <Cloud size={20} /> : <Database size={20} />}</span><StatusBadge value={source.status} /></div>
        <h2 className="mt-4 font-semibold">{source.name}</h2><p className="mt-1 text-xs capitalize text-ink/40">{source.type ?? source.kind ?? "Custom source"}</p>
        <div className="mt-5 flex items-center justify-between border-t border-ink/5 pt-4 text-xs text-ink/40"><span>Last sync<br /><strong className="mt-1 block font-medium text-ink/60">{formatDate(source.last_sync ?? source.last_synced_at)}</strong></span><div className="flex gap-1"><button className="rounded-lg p-2 hover:bg-cream disabled:opacity-30" disabled={working === source.id} aria-label={`Sync ${source.name}`} onClick={() => void action(`/sources/${source.id}/sync`, "POST")}><RefreshCw size={16} className={working === source.id ? "animate-spin" : ""} /></button><button className="rounded-lg p-2 hover:bg-red-50 hover:text-red-700" aria-label={`Delete ${source.name}`} onClick={() => window.confirm(`Remove ${source.name}?`) && void action(`/sources/${source.id}`, "DELETE")}><Trash2 size={16} /></button></div></div>
      </article>)}</div>}
  </>;
}
