import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { apiFetch, askBumper } from "../api";

type Session = { id: string; title: string };
type Turn = { question: string; answer: string; queries: string[] };
type Message = { sender: string; sent: string; body: string | null };
const starters = [
  "Which friends have I fallen out of touch with lately?",
  "How many characters did I send each month this year?",
  "Which group chats get the most haha reactions per message?",
];

function Answer({ turn }: { turn: Turn }) {
  const [source, setSource] = useState<Message | null>(null);
  async function cite(id: string) {
    try {
      setSource(await apiFetch<Message>("/api/ask/message/" + id));
    } catch {
      setSource({ sender: "Message unavailable", sent: "", body: "" });
    }
  }
  return <article className="space-y-4">
    <div className="ml-auto w-fit max-w-[90%] rounded-2xl rounded-br-sm bg-blue-600 px-4 py-2.5 text-white whitespace-pre-wrap break-words">{turn.question}</div>
    {turn.queries.length > 0 && <details className="text-xs text-gray-500">
      <summary className="cursor-pointer hover:text-blue-600">{turn.queries.length} SQL {turn.queries.length === 1 ? "query" : "queries"}</summary>
      {turn.queries.map((q,i) => <pre key={i} className="whitespace-pre-wrap break-all bg-gray-50 p-3 mt-2 rounded-lg">{q}</pre>)}
    </details>}
    <div className="answer">
      <Markdown remarkPlugins={[remarkGfm]} components={{
        img: () => null,
        a: ({href, children}) => {
          const id = href?.match(/^#msg-(\d+)$/)?.[1];
          return id ? <button className="text-blue-600 underline" onClick={() => cite(id)}>{children}</button>
            : href && /^https?:\/\//.test(href) ? <a className="text-blue-600 underline" href={href} target="_blank" rel="noreferrer">{children}</a> : <>{children}</>;
        },
      }}>{turn.answer}</Markdown>
    </div>
    {source && <aside className="rounded-xl bg-blue-50 p-4 text-sm">
      <button className="float-right text-blue-600" onClick={() => setSource(null)}>Close</button>
      <div className="font-semibold mb-2">{source.sender} · {source.sent}</div>
      <p className="whitespace-pre-wrap break-words">{source.body ?? "No text content"}</p>
    </aside>}
  </article>;
}

export default function Ask() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [session, setSession] = useState<string | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const busy = !!status || loading;

  function refresh() {
    apiFetch<Session[]>("/api/ask").then(setSessions).catch(() => setError("Could not load history. Check the backend."));
  }
  useEffect(() => {
    refresh();
    return () => controller.current?.abort();
  }, []);
  useEffect(() => { bottom.current?.scrollIntoView(); }, [turns.length, loading]);

  async function open(id: string | null) {
    if (busy) return;
    setError("");
    setLoading(true);
    try {
      const history = id ? await apiFetch<Turn[]>("/api/ask/history/" + id) : [];
      setTurns(history);
      setSession(id);
      setDraft("");
    } catch { setError("Could not load this conversation."); }
    finally { setLoading(false); }
  }

  async function send() {
    const question = draft.trim();
    if (!question || busy) return;
    const abort = new AbortController();
    controller.current = abort;
    setError("");
    setDraft("");
    setStatus("Starting");
    let turn: Turn = { question, answer: "", queries: [] };
    setTurns([...turns, turn]);
    try {
      await askBumper(question, session, abort.signal, event => {
        if (event.status) setStatus(event.status);
        if (event.sql) turn = { ...turn, queries: [...turn.queries, event.sql] };
        if (event.reset) turn = { ...turn, answer: "" };
        if (event.delta) {
          setStatus("Writing");
          turn = { ...turn, answer: turn.answer + event.delta };
        }
        if (event.answer && event.session) {
          setSession(event.session);
          turn = { ...turn, answer: event.answer };
          refresh();
        }
        const current = turn;
        setTurns([...turns, current]);
      });
    } catch (err) {
      setTurns(turns);
      setDraft(question);
      setError(abort.signal.aborted ? "Stopped." : (err as Error).message);
    } finally {
      setStatus("");
      controller.current = null;
    }
  }

  return <div className="flex flex-col md:flex-row h-[calc(100dvh-49px)] text-gray-800">
    <aside className="md:w-64 flex gap-2 md:block p-3 border-r border-gray-200 overflow-y-auto shrink-0">
      <button disabled={busy} onClick={() => open(null)} className="bg-white border rounded-lg text-sm font-medium py-2 px-3 md:w-full hover:border-blue-400">＋ New chat</button>
      <select aria-label="Chat history" disabled={busy} className="md:hidden min-w-0 flex-1 rounded-lg text-sm bg-white border px-2" value={session ?? ""} onChange={e => open(e.target.value || null)}>
        <option value="">Recent chats</option>
        {sessions.map(s => <option key={s.id} value={s.id}>{s.title}</option>)}
      </select>
      <div className="hidden md:block mt-6">
        <h2 className="text-xs font-semibold text-gray-500 px-3 mb-2">Recent chats</h2>
        {sessions.map(s => <button disabled={busy} key={s.id} title={s.title} onClick={() => open(s.id)}
          className={"block truncate w-full text-left px-3 py-2 rounded-lg text-sm " + (session === s.id ? "bg-blue-100 text-blue-800" : "hover:bg-gray-200")}>{s.title}</button>)}
      </div>
    </aside>
    <main className="bg-white flex-1 flex flex-col min-w-0 min-h-0">
      <div className="flex-1 overflow-y-auto px-5">
        <div className="max-w-3xl mx-auto py-8 space-y-9">
          {!turns.length && !loading && <div className="max-w-lg mx-auto pt-[10vh]">
            <h1 className="text-3xl font-semibold tracking-tight mb-2">Ask Bumper</h1>
            <p className="text-gray-500 mb-7">Search your messages, follow a thread, or explore a trend.</p>
            {starters.map(q => <button key={q} className="text-left text-sm block w-full border rounded-xl p-4 mb-3 hover:border-blue-400 hover:bg-blue-50" onClick={() => { setDraft(q); input.current?.focus(); }}>{q}</button>)}
          </div>}
          {turns.map((turn, i) => <Answer key={i + turn.question} turn={turn} />)}
          <div ref={bottom} />
        </div>
      </div>
      <div className="w-full max-w-3xl mx-auto px-4 pb-4 pt-2">
        <div role="status" className="text-sm text-blue-600 mb-2">{loading ? "Loading…" : status && status + "…"}</div>
        {error && <p role="alert" className="text-sm text-red-700 mb-2">{error}</p>}
        <form onSubmit={e => { e.preventDefault(); send(); }} className="rounded-2xl border shadow-sm p-3 flex items-end gap-3 focus-within:border-blue-400">
          <textarea ref={input} placeholder={session ? "Ask a follow-up…" : "Ask about your messages…"} value={draft} maxLength={16000} rows={2} disabled={busy}
            className="resize-none flex-1 min-w-0 outline-none p-1 bg-white" onChange={e => setDraft(e.target.value)}
            onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} />
          {status ? <button type="button" onClick={() => controller.current?.abort()} className="border px-4 py-2 rounded-xl">Stop</button>
            : <button type="submit" disabled={!draft.trim() || busy} className="bg-blue-600 text-white disabled:bg-gray-300 px-4 py-2 rounded-xl font-medium">Ask</button>}
        </form>
        <p className="mt-2 text-xs text-center text-gray-500">Questions and query results go to Codex. Chat history is saved locally.</p>
      </div>
    </main>
  </div>;
}
