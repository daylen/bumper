const BASE = "";

export function isLoggedIn(): boolean {
  return true;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
    Authorization: "Bearer bumper-local",
  };
  const res = await fetch(`${BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed: ${res.status}`);
  }
  return res.json();
}

export interface AskEvent {
  session?: string;
  answer?: string;
  status?: string;
  sql?: string;
  error?: string;
  reset?: boolean;
  delta?: string;
}

export async function askBumper(question: string, session: string | null,
  signal: AbortSignal, update: (event: AskEvent) => void) {
  const response = await fetch("/api/ask", {
    method: "POST",
    headers: { Authorization: "Bearer bumper-local", "Content-Type": "application/json" },
    body: JSON.stringify({ question, session }),
    signal,
  });
  if (!response.ok || !response.body) throw new Error("Could not start the query.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) throw new Error("Connection closed before the answer finished.");
    buffer += value;
    const lines = buffer.split("\n");
    buffer = lines.pop()!;
    for (const line of lines) {
      if (!line.trim()) continue;
      const event: AskEvent = JSON.parse(line);
      if (event.error) throw new Error(event.error);
      update(event);
      if (event.answer) return;
    }
  }
}
