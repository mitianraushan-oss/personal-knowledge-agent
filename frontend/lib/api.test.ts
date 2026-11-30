import { afterEach, describe, expect, it, vi } from "vitest";
import { auth, formatBytes, getList, streamChat } from "./api";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("auth", () => {
  it("stores and clears the bearer token", () => {
    auth.setToken("secret");
    expect(auth.getToken()).toBe("secret");
    auth.setToken("");
    expect(auth.getToken()).toBe("");
  });
});

describe("API response helpers", () => {
  it("normalizes list envelopes", () => {
    expect(getList({ items: ["one"] })).toEqual(["one"]);
    expect(getList(["one"])).toEqual(["one"]);
  });

  it("formats file sizes", () => {
    expect(formatBytes(1024)).toBe("1.0 KB");
    expect(formatBytes(undefined)).toBe("—");
  });
});

describe("streaming chat", () => {
  it("parses SSE JSON and citation metadata", async () => {
    const chunks = [
      'data: {"delta":"Hello "}\n\n',
      'data: {"content":"world","citations":[{"id":"1","title":"Note"}],"session_id":"chat-1"}\n\ndata: [DONE]\n\n'
    ];
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(new ReadableStream({
      start(controller) {
        chunks.forEach((chunk) => controller.enqueue(new TextEncoder().encode(chunk)));
        controller.close();
      }
    }), { status: 200 })));
    const texts: string[] = [];
    let citations: unknown[] = [];
    let session = "";
    await streamChat("hi", (text) => texts.push(text), (items, id) => { citations = items; session = id ?? ""; });
    expect(texts.join("")).toBe("Hello world");
    expect(citations).toHaveLength(1);
    expect(session).toBe("chat-1");
  });
});
