"use client";

import { ChangeEvent, DragEvent, useRef, useState } from "react";
import { File, FileText, Trash2, Upload, X } from "lucide-react";
import { EmptyState, ErrorState, Loading, PageHeader, StatusBadge } from "@/components/ui";
import { api, formatBytes, formatDate, getList } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import type { DocumentItem } from "@/lib/types";

export default function DocumentsPage() {
  const { data: payload, error, loading, refresh, setData } = useApi<DocumentItem[] | { items: DocumentItem[] }>(async () => api("/documents"));
  const documents = payload ? getList(payload) : [];
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [queue, setQueue] = useState<File[]>([]);
  const [filter, setFilter] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  function addFiles(files: FileList | File[]) {
    const next = Array.from(files).filter((file) => file.size <= 50 * 1024 * 1024);
    if (next.length !== files.length) setUploadError("Files larger than 50 MB were skipped.");
    setQueue((old) => [...old, ...next].filter((item, index, all) => all.findIndex((entry) => entry.name === item.name && entry.size === item.size) === index));
  }
  async function upload() {
    if (!queue.length) return;
    setUploading(true); setUploadError("");
    try {
      for (const file of queue) {
        const form = new FormData();
        form.append("files", file);
        await api("/documents/upload", { method: "POST", body: form });
      }
      setQueue([]); await refresh();
    } catch (cause) { setUploadError(cause instanceof Error ? cause.message : "Upload failed"); }
    finally { setUploading(false); }
  }
  async function remove(id: string) {
    if (!window.confirm("Delete this document and its indexed passages?")) return;
    try {
      await api(`/documents/${id}`, { method: "DELETE" });
      setData((current) => current ? (Array.isArray(current) ? current.filter((item) => item.id !== id) : { ...current, items: current.items.filter((item) => item.id !== id) }) : current);
    } catch (cause) { setUploadError(cause instanceof Error ? cause.message : "Delete failed"); }
  }
  const visible = documents.filter((item) => `${item.name ?? ""} ${item.filename ?? ""} ${item.title ?? ""}`.toLowerCase().includes(filter.toLowerCase()));

  return <>
    <PageHeader eyebrow="Knowledge library" title="Documents" description="Upload and manage the source material that powers your personal knowledge agent."
      action={<button className="button-primary" onClick={() => inputRef.current?.click()}><Upload size={17} />Upload documents</button>} />
    <input ref={inputRef} type="file" className="hidden" multiple accept=".pdf,.txt,.md,.csv,.doc,.docx" onChange={(event: ChangeEvent<HTMLInputElement>) => { if (event.target.files) addFiles(event.target.files); event.target.value = ""; }} />
    {queue.length > 0 && <div className="card mb-6 p-5"><div className="mb-4 flex items-center justify-between"><h2 className="font-semibold">Ready to upload <span className="text-sm text-ink/40">({queue.length})</span></h2><button className="text-xs font-bold text-ink/50" onClick={() => setQueue([])}>Clear</button></div><div className="mb-4 space-y-2">{queue.map((file, index) => <div key={`${file.name}-${index}`} className="flex items-center gap-3 rounded-xl bg-cream px-4 py-3"><File size={16} className="text-forest" /><span className="flex-1 truncate text-sm">{file.name}</span><span className="text-xs text-ink/40">{formatBytes(file.size)}</span><button aria-label={`Remove ${file.name}`} onClick={() => setQueue((old) => old.filter((_, itemIndex) => itemIndex !== index))}><X size={15} /></button></div>)}</div><button className="button-primary" disabled={uploading} onClick={() => void upload()}>{uploading ? "Uploading…" : "Start upload"}</button></div>}
    {uploadError && <div className="mb-5 rounded-xl bg-red-50 p-4 text-sm text-red-700">{uploadError}</div>}
    <div className="card mb-6 flex flex-col items-center justify-between gap-4 border-dashed bg-white/70 p-6 md:flex-row" onDragOver={(event: DragEvent) => event.preventDefault()} onDrop={(event: DragEvent) => { event.preventDefault(); addFiles(event.dataTransfer.files); }}>
      <div className="flex items-center gap-4"><span className="grid h-11 w-11 place-items-center rounded-xl bg-accent/60"><Upload size={20} /></span><div><p className="font-semibold">Drop files here to add them to your knowledge</p><p className="mt-1 text-xs text-ink/45">PDF, Word, text, Markdown or CSV · up to 50 MB each</p></div></div><button className="button-secondary" onClick={() => inputRef.current?.click()}>Choose files</button>
    </div>
    <div className="mb-4 flex items-center justify-between gap-4"><p className="text-xs font-bold uppercase tracking-widest text-ink/40">{documents.length} documents</p><input className="input max-w-xs py-2.5" placeholder="Filter documents…" value={filter} onChange={(event) => setFilter(event.target.value)} /></div>
    {loading ? <Loading /> : error ? <ErrorState message={error} retry={() => void refresh()} /> : !documents.length ? <EmptyState title="Your library is waiting" description="Upload your first document or connect a data source to start building grounded answers." action={<button className="button-primary" onClick={() => inputRef.current?.click()}>Upload a document</button>} /> :
      <div className="card overflow-hidden"><div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm"><thead className="border-b border-ink/10 bg-cream/70 text-xs uppercase tracking-wider text-ink/40"><tr><th className="px-5 py-4">Document</th><th className="px-5 py-4">Status</th><th className="px-5 py-4">Size</th><th className="px-5 py-4">Added</th><th className="px-5 py-4 text-right">Actions</th></tr></thead><tbody>
        {visible.map((doc) => <tr className="border-b border-ink/5 last:border-0" key={doc.id}><td className="px-5 py-4"><div className="flex items-center gap-3"><span className="grid h-9 w-9 place-items-center rounded-lg bg-cream text-forest"><FileText size={17} /></span><div><p className="font-semibold">{doc.title ?? doc.name ?? doc.filename ?? "Untitled document"}</p><p className="mt-0.5 text-xs text-ink/40">{doc.chunks ? `${doc.chunks} indexed chunks · ` : ""}{doc.source || doc.mime_type || "Upload"}</p></div></div></td><td className="px-5 py-4"><StatusBadge value={doc.status} /></td><td className="px-5 py-4 text-ink/55">{formatBytes(doc.size)}</td><td className="px-5 py-4 text-ink/55">{formatDate(doc.created_at)}</td><td className="px-5 py-4 text-right"><button aria-label={`Delete ${doc.title ?? doc.name ?? "document"}`} className="rounded-lg p-2 text-ink/30 hover:bg-red-50 hover:text-red-700" onClick={() => void remove(doc.id)}><Trash2 size={16} /></button></td></tr>)}
        {!visible.length && <tr><td colSpan={5} className="p-10 text-center text-sm text-ink/40">No documents match this filter.</td></tr>}
      </tbody></table></div></div>}
  </>;
}
