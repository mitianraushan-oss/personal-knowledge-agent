"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import {
  Activity, BookOpen, Clock3, Database, FileText, Menu, MessageSquare,
  Network, Search, Settings, Sparkles, X
} from "lucide-react";

const links = [
  { href: "/", label: "Chat", icon: MessageSquare },
  { href: "/search", label: "Search", icon: Search },
  { href: "/documents", label: "Documents", icon: FileText },
  { href: "/graph", label: "Knowledge graph", icon: Network },
  { href: "/timeline", label: "Timeline", icon: Clock3 },
  { href: "/sources", label: "Data sources", icon: Database },
  { href: "/analytics", label: "Analytics", icon: Activity }
];

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const isActive = (href: string) => href === "/" ? pathname === "/" : pathname.startsWith(href);
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[260px_1fr]">
      <button
        aria-label="Open navigation"
        className="fixed left-4 top-4 z-40 rounded-xl bg-ink p-3 text-white shadow-lg lg:hidden"
        onClick={() => setOpen(true)}
      ><Menu size={18} /></button>
      {open && <button aria-label="Close navigation" className="fixed inset-0 z-40 bg-ink/40 lg:hidden" onClick={() => setOpen(false)} />}
      <aside className={`fixed inset-y-0 left-0 z-50 flex w-[260px] flex-col bg-ink px-4 py-6 text-white transition-transform lg:static lg:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="mb-10 flex items-center justify-between px-2">
          <Link href="/" className="flex items-center gap-3" onClick={() => setOpen(false)}>
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-accent text-ink"><BookOpen size={20} /></span>
            <span><strong className="block text-sm">Personal Knowledge</strong><span className="text-xs text-white/50">AI workspace</span></span>
          </Link>
          <button className="lg:hidden" aria-label="Close menu" onClick={() => setOpen(false)}><X size={20} /></button>
        </div>
        <nav className="flex-1 space-y-1" aria-label="Main navigation">
          {links.map(({ href, label, icon: Icon }) => (
            <Link key={href} href={href} onClick={() => setOpen(false)} className={`flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium transition ${isActive(href) ? "bg-accent text-ink" : "text-white/65 hover:bg-white/10 hover:text-white"}`}>
              <Icon size={18} />{label}
            </Link>
          ))}
        </nav>
        <div className="space-y-3">
          <div className="rounded-xl border border-white/10 bg-white/5 p-4">
            <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-accent"><Sparkles size={14} /> Private by design</div>
            <p className="text-xs leading-relaxed text-white/50">Answers are grounded in your connected knowledge.</p>
          </div>
          <Link href="/settings" className={`flex items-center gap-3 rounded-xl px-3 py-3 text-sm ${pathname === "/settings" ? "bg-accent text-ink" : "text-white/65 hover:bg-white/10"}`} onClick={() => setOpen(false)}>
            <Settings size={18} />Settings
          </Link>
        </div>
      </aside>
      <main className="min-w-0 px-5 pb-10 pt-20 md:px-8 lg:pt-8 xl:px-12">{children}</main>
    </div>
  );
}
