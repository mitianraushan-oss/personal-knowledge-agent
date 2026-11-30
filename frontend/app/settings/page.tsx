"use client";

import { FormEvent, useState } from "react";
import { Check, Eye, EyeOff, KeyRound, Server, ShieldCheck } from "lucide-react";
import { PageHeader } from "@/components/ui";
import { api, auth, endpoint } from "@/lib/api";
import { useBrowserValue } from "@/lib/use-browser-value";

export default function SettingsPage() {
  // Edits are kept as drafts on top of the values stored in this browser.
  const storedToken = useBrowserValue(() => auth.getToken(), "");
  const storedStreaming = useBrowserValue(() => localStorage.getItem("pka_streaming") !== "false", true);
  const storedCitations = useBrowserValue(() => localStorage.getItem("pka_citations") !== "false", true);
  const [draftToken, setToken] = useState<string>();
  const [draftStreaming, setStreaming] = useState<boolean>();
  const [draftCitations, setCitations] = useState<boolean>();
  const token = draftToken ?? storedToken;
  const streaming = draftStreaming ?? storedStreaming;
  const citations = draftCitations ?? storedCitations;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [signingIn, setSigningIn] = useState(false);
  const [visible, setVisible] = useState(false);
  const [saved, setSaved] = useState(false);
  const [health, setHealth] = useState<"idle" | "checking" | "connected" | "failed">("idle");
  const [healthMessage, setHealthMessage] = useState("");

  function save(event: FormEvent) {
    event.preventDefault(); auth.setToken(token.trim());
    localStorage.setItem("pka_streaming", String(streaming));
    localStorage.setItem("pka_citations", String(citations));
    setSaved(true); setTimeout(() => setSaved(false), 2500);
  }
  async function check() {
    setHealth("checking"); setHealthMessage("");
    try {
      await api("/health/ready");
      setHealth("connected"); setHealthMessage("The API is responding.");
    } catch (cause) {
      setHealth("failed"); setHealthMessage(cause instanceof Error ? cause.message : "Unable to reach the API");
    }
  }
  async function signIn() {
    setSigningIn(true); setHealthMessage("");
    try {
      const result = await api<{ access_token: string }>("/auth/token", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ username: email, password })
      });
      setToken(result.access_token);
      auth.setToken(result.access_token);
      setPassword("");
      setHealth("connected");
      setHealthMessage("Signed in successfully.");
    } catch (cause) {
      setHealth("failed");
      setHealthMessage(cause instanceof Error ? cause.message : "Sign in failed");
    } finally {
      setSigningIn(false);
    }
  }
  async function createAccount() {
    setSigningIn(true); setHealthMessage("");
    try {
      await api("/auth/register", { method: "POST", body: JSON.stringify({ email, password, display_name: email.split("@")[0] }) });
    } catch (cause) {
      setHealth("failed");
      setHealthMessage(cause instanceof Error ? cause.message : "Account creation failed");
      setSigningIn(false);
      return;
    }
    await signIn();
  }
  return <div className="max-w-4xl">
    <PageHeader eyebrow="Workspace preferences" title="Settings" description="Manage access to your knowledge agent and choose how your workspace behaves." />
    <form onSubmit={save} className="space-y-5">
      <section className="card p-6"><div className="mb-6 flex items-start gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-cream text-forest"><KeyRound size={19} /></span><div><h2 className="font-semibold">Authentication</h2><p className="mt-1 text-sm text-ink/45">Your bearer token is stored only in this browser and attached to API requests.</p></div></div>
        <div className="mb-5 grid gap-3 border-b border-ink/10 pb-5 md:grid-cols-[1fr_1fr_auto_auto]"><label className="text-xs font-semibold">Email<input className="input mt-2" type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" /></label><label className="text-xs font-semibold">Password<input className="input mt-2" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} /></label><button type="button" className="button-secondary md:mt-6" disabled={signingIn || !email || !password} onClick={() => void signIn()}>{signingIn ? "Signing in…" : "Sign in"}</button><button type="button" className="button-secondary md:mt-6" disabled={signingIn || !email || password.length < 10} title="Passwords need at least 10 characters" onClick={() => void createAccount()}>Create account</button></div>
        <label className="text-xs font-semibold">Access token<div className="relative mt-2"><input className="input pr-12" type={visible ? "text" : "password"} autoComplete="off" value={token} onChange={(event) => setToken(event.target.value)} placeholder="Paste your API access token" /><button type="button" aria-label={visible ? "Hide token" : "Show token"} className="absolute right-4 top-3.5 text-ink/35" onClick={() => setVisible(!visible)}>{visible ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></label>
        <p className="mt-2 text-xs text-ink/40">Set a valid JWT or API token if authentication is enabled by your backend. Clear the field to sign out.</p>
      </section>
      <section className="card p-6"><div className="mb-6 flex items-start gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-cream text-forest"><Server size={19} /></span><div><h2 className="font-semibold">API connection</h2><p className="mt-1 text-sm text-ink/45">Configured at build time through your environment.</p></div></div><div className="flex flex-col gap-3 sm:flex-row sm:items-center"><code className="min-w-0 flex-1 overflow-hidden text-ellipsis rounded-xl bg-cream px-4 py-3 text-xs text-forest">{endpoint("/health/ready")}</code><button type="button" className="button-secondary shrink-0" disabled={health === "checking"} onClick={() => void check()}>{health === "checking" ? "Checking…" : "Test connection"}</button></div>{health !== "idle" && <p className={`mt-3 text-sm ${health === "connected" ? "text-green-700" : health === "failed" ? "text-red-700" : "text-ink/45"}`}>{healthMessage}</p>}</section>
      <section className="card p-6"><div className="mb-6 flex items-start gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-cream text-forest"><ShieldCheck size={19} /></span><div><h2 className="font-semibold">Answer preferences</h2><p className="mt-1 text-sm text-ink/45">Control presentation defaults in this browser.</p></div></div><div className="divide-y divide-ink/5">
        <label className="flex cursor-pointer items-center justify-between gap-4 py-4"><span><strong className="block text-sm">Stream responses</strong><span className="mt-1 block text-xs text-ink/40">Display the answer as it is generated.</span></span><input type="checkbox" className="h-5 w-5 accent-forest" checked={streaming} onChange={(event) => setStreaming(event.target.checked)} /></label>
        <label className="flex cursor-pointer items-center justify-between gap-4 py-4"><span><strong className="block text-sm">Show source citations</strong><span className="mt-1 block text-xs text-ink/40">Display source evidence beneath grounded answers.</span></span><input type="checkbox" className="h-5 w-5 accent-forest" checked={citations} onChange={(event) => setCitations(event.target.checked)} /></label>
      </div></section>
      <div className="flex items-center justify-end gap-4"><span className={`flex items-center gap-1 text-sm text-green-700 transition ${saved ? "opacity-100" : "opacity-0"}`}><Check size={15} />Saved</span><button className="button-primary">Save settings</button></div>
    </form>
  </div>;
}
