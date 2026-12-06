import { API, ApiError, getCookie } from "@/lib/api";

export type AssistantEvent =
  | { type: "meta"; conversation_id: string; mode: "rag" | "retrieval_only"; sources: { id: string; title: string; authors: string[] }[] }
  | { type: "delta"; text: string }
  | { type: "error"; message: string }
  | { type: "done" };

/** Parse a text/event-stream body into AssistantEvents. */
export async function* streamChat(message: string, conversationId: string | null, signal?: AbortSignal): AsyncGenerator<AssistantEvent> {
  const res = await fetch(`${API}/assistant/chat/stream`, {
    method: "POST",
    credentials: "same-origin",
    signal,
    headers: { "Content-Type": "application/json", "X-CSRF-Token": getCookie("ss_csrf") ?? "" },
    body: JSON.stringify({ message, conversation_id: conversationId }),
  });
  if (!res.ok || !res.body) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, data?.error?.code ?? "http_error", data?.error?.message ?? "The assistant is unavailable.");
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      for (const line of chunk.split("\n")) {
        if (line.startsWith("data: ")) yield JSON.parse(line.slice(6)) as AssistantEvent;
      }
    }
  }
}
