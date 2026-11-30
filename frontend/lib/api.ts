const baseUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const prefix = process.env.NEXT_PUBLIC_API_PREFIX ?? "/api/v1";
const TOKEN_KEY = "pka_access_token";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export const auth = {
  getToken: () => (typeof window === "undefined" ? "" : window.localStorage.getItem(TOKEN_KEY) ?? ""),
  setToken: (token: string) => {
    if (typeof window === "undefined") return;
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  }
};

export function endpoint(path: string) {
  return `${baseUrl.replace(/\/$/, "")}${prefix}${path.startsWith("/") ? path : `/${path}`}`;
}

function headers(extra?: HeadersInit) {
  const token = auth.getToken();
  return { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...extra };
}

async function parse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      detail = payload.detail ?? payload.message ?? detail;
      if (Array.isArray(detail)) detail = detail.map((item) => item.msg ?? String(item)).join(", ");
    } catch {
      detail = (await response.text().catch(() => "")) || detail;
    }
    if (response.status === 401) auth.setToken("");
    throw new ApiError(detail, response.status);
  }
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

export async function api<T>(path: string, init: RequestInit = {}) {
  const isForm = init.body instanceof FormData || init.body instanceof URLSearchParams;
  const response = await fetch(endpoint(path), {
    ...init,
    headers: headers(isForm ? init.headers : { "Content-Type": "application/json", ...init.headers })
  });
  return parse<T>(response);
}

export function getList<T>(payload: T[] | { items?: T[]; results?: T[]; data?: T[] }): T[] {
  return Array.isArray(payload) ? payload : payload.items ?? payload.results ?? payload.data ?? [];
}

export async function streamChat(
  message: string,
  onText: (text: string) => void,
  onMeta: (citations: import("./types").Citation[], sessionId?: string) => void,
  options: { signal?: AbortSignal; sessionId?: string } = {}
) {
  const response = await fetch(endpoint("/chat"), {
    method: "POST",
    headers: headers({ "Content-Type": "application/json", Accept: "text/event-stream" }),
    signal: options.signal,
    body: JSON.stringify({ message, conversation_id: options.sessionId })
  });
  if (!response.ok || !response.body) {
    await parse<never>(response);
    return;
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split(/\r?\n\r?\n|\n/);
    buffer = events.pop() ?? "";
    for (const event of events) {
      const lines = event.split(/\r?\n/);
      for (const line of lines) {
        const raw = line.replace(/^data:\s?/, "").trim();
        if (!raw || raw === "[DONE]") continue;
        try {
          const payload = JSON.parse(raw);
          const citations = payload.citations ?? payload.sources;
          if (citations) onMeta(citations, payload.conversation_id ?? payload.session_id);
          const text = payload.delta?.content ?? payload.delta ?? payload.content ?? payload.answer ?? payload.message ?? payload.text;
          if (typeof text === "string") onText(text);
          else if (payload.message && typeof payload.message === "string") onText(payload.message);
        } catch {
          onText(raw);
        }
      }
    }
  }
  if (buffer.trim()) {
    const raw = buffer.replace(/^data:\s?/, "").trim();
    try {
      const payload = JSON.parse(raw);
      const citations = payload.citations ?? payload.sources;
      if (citations) onMeta(citations, payload.conversation_id ?? payload.session_id);
      const text = payload.content ?? payload.answer ?? payload.message ?? payload.text ?? "";
      if (text) onText(text);
    } catch {
      onText(raw);
    }
  }
}

export function formatDate(value?: string) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function formatBytes(value?: number) {
  if (!value) return "—";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / 1024 ** index).toFixed(index ? 1 : 0)} ${units[index]}`;
}
