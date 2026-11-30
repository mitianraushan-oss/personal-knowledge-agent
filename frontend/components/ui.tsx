import { AlertCircle, Inbox, RefreshCw } from "lucide-react";

export function PageHeader({ eyebrow, title, description, action }: {
  eyebrow: string; title: string; description: string; action?: React.ReactNode;
}) {
  return (
    <header className="mb-8 flex flex-col justify-between gap-5 md:flex-row md:items-end">
      <div><p className="eyebrow mb-2">{eyebrow}</p><h1 className="page-title">{title}</h1><p className="mt-3 max-w-2xl text-sm leading-6 text-ink/55">{description}</p></div>
      {action}
    </header>
  );
}

export function Loading({ label = "Loading your knowledge…" }: { label?: string }) {
  return <div className="card grid min-h-52 place-items-center p-8"><div className="text-center"><RefreshCw className="mx-auto mb-3 animate-spin text-forest" size={22} /><p className="text-sm text-ink/50">{label}</p></div></div>;
}

export function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="card flex min-h-44 items-start gap-4 border-red-200 bg-red-50 p-6 text-red-800">
    <AlertCircle className="mt-0.5 shrink-0" size={20} /><div><h2 className="font-semibold">Unable to load data</h2><p className="mt-1 text-sm">{message}</p>{retry && <button className="mt-4 text-sm font-bold underline" onClick={retry}>Try again</button>}</div>
  </div>;
}

export function EmptyState({ title = "Nothing here yet", description, action }: { title?: string; description: string; action?: React.ReactNode }) {
  return <div className="card grid min-h-60 place-items-center p-8 text-center"><div><span className="mx-auto mb-4 grid h-12 w-12 place-items-center rounded-full bg-cream"><Inbox size={22} className="text-forest" /></span><h2 className="font-semibold">{title}</h2><p className="mx-auto mt-2 max-w-md text-sm text-ink/50">{description}</p>{action && <div className="mt-5">{action}</div>}</div></div>;
}

export function StatusBadge({ value = "unknown" }: { value?: string }) {
  const good = /ready|completed|indexed|active|connected|success/i.test(value);
  const warn = /pending|processing|sync|running/i.test(value);
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-[11px] font-bold capitalize ${good ? "bg-green-100 text-green-800" : warn ? "bg-amber-100 text-amber-800" : "bg-slate-100 text-slate-600"}`}>{value}</span>;
}

export function CitationBadge({ index }: { index: number }) {
  return <span className="inline-flex h-5 min-w-5 items-center justify-center rounded bg-accent px-1 text-[10px] font-bold text-ink">[{index}]</span>;
}
