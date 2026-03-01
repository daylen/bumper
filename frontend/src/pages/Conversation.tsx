import { useEffect, useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { apiFetch } from "../api";
import AuthImage from "../components/AuthImage";
import InsightsPanel from "../components/InsightsPanel";

interface Reaction {
  emoji: string;
  from_me: boolean;
}

interface MessageAttachment {
  id: number;
  mime_type: string | null;
  name: string | null;
}

interface Message {
  text: string | null;
  is_from_me: boolean;
  timestamp: number;
  reactions?: Reaction[];
  attachments?: MessageAttachment[];
}

function formatTimestamp(unix: number): string {
  const date = new Date(unix * 1000);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHr = Math.floor(diffMin / 60);
  const diffDays = Math.floor(diffHr / 24);

  if (diffSec < 60) return "just now";
  if (diffMin < 60) return `${diffMin}m ago`;
  if (diffHr < 24) return `${diffHr}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;

  const sameYear = date.getFullYear() === now.getFullYear();
  return date.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    ...(sameYear ? {} : { year: "numeric" }),
  }) + " " + date.toLocaleTimeString(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });
}

function shouldShowTimestamp(messages: Message[], index: number): boolean {
  if (index === 0) return true;
  const prev = messages[index - 1].timestamp;
  const curr = messages[index].timestamp;
  // Show timestamp if gap > 1 hour
  return curr - prev > 3600;
}

interface Stats {
  handle_id: number;
  phone_or_email: string;
  total_messages: number;
  sent: number;
  received: number;
  display_name: string | null;
}

interface ConversationProps {
  handleIdOverride?: number;
  hideBackButton?: boolean;
  hideReplySuggestion?: boolean;
  className?: string;
}

export default function Conversation({ handleIdOverride, hideBackButton, hideReplySuggestion, className }: ConversationProps = {}) {
  const { handleId } = useParams<{ handleId: string }>();
  const navigate = useNavigate();
  const id = handleIdOverride ?? Number(handleId);
  const bottomRef = useRef<HTMLDivElement>(null);

  const [messages, setMessages] = useState<Message[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const [suggestion, setSuggestion] = useState<string | null>(null);
  const [suggestionType, setSuggestionType] = useState<"reply" | "reachout" | "gift">("reply");
  const [debugSystemPrompt, setDebugSystemPrompt] = useState<string | null>(null);
  const [debugUserPrompt, setDebugUserPrompt] = useState<string | null>(null);
  const [loadingReply, setLoadingReply] = useState(false);
  const [loadingReachout, setLoadingReachout] = useState(false);
  const [loadingGift, setLoadingGift] = useState(false);
  const [replyError, setReplyError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<Message[]>(`/api/friends/${id}/conversation?limit=50`),
      apiFetch<Stats>(`/api/friends/${id}/stats`),
    ])
      .then(([msgs, s]) => {
        setMessages(msgs);
        setStats(s);
      })
      .finally(() => setLoading(false));
  }, [id]);

  const scrollToBottom = () => {
    bottomRef.current?.scrollIntoView();
  };

  useEffect(() => {
    if (!loading) scrollToBottom();
  }, [loading]);

  // Clear suggestion on person change
  useEffect(() => {
    setSuggestion(null);
    setDebugSystemPrompt(null);
    setDebugUserPrompt(null);
    setReplyError(null);
  }, [id]);

  const suggestionLabel = suggestionType === "gift" ? "Gift ideas:" : suggestionType === "reachout" ? "Suggested reachout:" : "Suggested reply:";

  const anyLoading = loadingReply || loadingReachout || loadingGift;

  async function handleSuggest(reachout: boolean) {
    const setLoading = reachout ? setLoadingReachout : setLoadingReply;
    setLoading(true);
    setReplyError(null);
    try {
      const res = await apiFetch<{ suggestion: string; debug_system_prompt: string | null; debug_user_prompt: string | null }>(
        `/api/friends/${id}/suggest-reply?reachout=${reachout}`,
        { method: "POST" }
      );
      setSuggestion(res.suggestion);
      setDebugSystemPrompt(res.debug_system_prompt);
      setDebugUserPrompt(res.debug_user_prompt);
      setSuggestionType(reachout ? "reachout" : "reply");
      setTimeout(() => scrollToBottom(), 0);
    } catch (e: any) {
      setReplyError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSuggestGift() {
    setLoadingGift(true);
    setReplyError(null);
    try {
      const res = await apiFetch<{ suggestion: string; debug_system_prompt: string | null; debug_user_prompt: string | null }>(
        `/api/friends/${id}/suggest-gift`,
        { method: "POST" }
      );
      setSuggestion(res.suggestion);
      setDebugSystemPrompt(res.debug_system_prompt);
      setDebugUserPrompt(res.debug_user_prompt);
      setSuggestionType("gift");
      setTimeout(() => scrollToBottom(), 0);
    } catch (e: any) {
      setReplyError(e.message);
    } finally {
      setLoadingGift(false);
    }
  }

  if (loading) {
    return (
      <div className={className ?? "max-w-lg mx-auto px-4 py-6"}>
        <p className="text-gray-500 text-sm">Loading...</p>
      </div>
    );
  }

  return (
    <div className={`${className ?? "max-w-lg mx-auto"} flex flex-col h-[calc(100vh-49px)]`}>
      <div className="sticky top-0 z-10 bg-gray-50 px-4 pt-4 pb-3 border-b border-gray-200">
        {!hideBackButton && (
          <button
            onClick={() => navigate(-1)}
            className="text-blue-600 text-sm mb-2 hover:underline"
          >
            &larr; Back
          </button>
        )}

        {stats && (
          <div>
            <h2 className="text-lg font-semibold">{stats.display_name ?? stats.phone_or_email}</h2>
            <p className="text-sm text-gray-500">
              {stats.total_messages} total — {stats.sent} sent, {stats.received}{" "}
              received
            </p>
          </div>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-4">
        <div className="space-y-2">
          {messages.map((m, i) => (
            <div key={i} className={m.reactions && m.reactions.length > 0 ? "mb-4" : ""}>
              {shouldShowTimestamp(messages, i) && (
                <p className="text-center text-xs text-gray-400 my-3">
                  {formatTimestamp(m.timestamp)}
                </p>
              )}
              <div
                className={`flex ${m.is_from_me ? "justify-end" : "justify-start"}`}
              >
                <div className="relative max-w-[75%]">
                  {m.attachments && m.attachments.length > 0 && (
                    <div className="mb-1">
                      {m.attachments.map((att) =>
                        att.mime_type?.startsWith("image/") ? (
                          <AuthImage
                            key={att.id}
                            src={`/api/attachments/${att.id}`}
                            alt={att.name || "image"}
                            className={`max-w-full rounded-2xl ${
                              m.is_from_me ? "rounded-br-sm" : "rounded-bl-sm"
                            }`}
                            onLoad={scrollToBottom}
                          />
                        ) : (
                          <div
                            key={att.id}
                            className={`px-3 py-2 rounded-2xl text-sm ${
                              m.is_from_me
                                ? "bg-blue-600 text-white rounded-br-sm"
                                : "bg-gray-200 text-gray-900 rounded-bl-sm"
                            }`}
                          >
                            {att.mime_type?.startsWith("video/") ? "\uD83C\uDFA5 " :
                             att.mime_type?.startsWith("audio/") ? "\uD83C\uDFA4 " :
                             "\uD83D\uDCCE "}
                            {att.name || "attachment"}
                          </div>
                        )
                      )}
                    </div>
                  )}
                  {(m.text || !m.attachments || m.attachments.length === 0) && (
                  <div
                    className={`px-3 py-2 rounded-2xl text-sm ${
                      m.is_from_me
                        ? "bg-blue-600 text-white rounded-br-sm"
                        : "bg-gray-200 text-gray-900 rounded-bl-sm"
                    }`}
                  >
                    {m.text || "(attachment)"}
                  </div>
                  )}
                  {m.reactions && m.reactions.length > 0 && (
                    <div
                      className={`absolute -bottom-3 ${
                        m.is_from_me ? "right-2" : "left-2"
                      } flex gap-0.5`}
                    >
                      <span className="bg-white border border-gray-200 rounded-full px-1 py-0.5 text-xs shadow-sm">
                        {[...new Set(m.reactions.map((r) => r.emoji))].join("")}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Suggest Reply / Reachout / Gift buttons */}
        <div className="mt-4 mb-2 flex gap-2">
          <button
            onClick={() => handleSuggest(false)}
            disabled={anyLoading}
            className="flex-1 py-2 px-4 bg-blue-600 text-white rounded-lg font-medium disabled:opacity-50 hover:bg-blue-700 transition-colors"
          >
            {loadingReply ? "Thinking..." : "Suggest Reply"}
          </button>
          <button
            onClick={() => handleSuggest(true)}
            disabled={anyLoading}
            className="flex-1 py-2 px-4 bg-green-600 text-white rounded-lg font-medium disabled:opacity-50 hover:bg-green-700 transition-colors"
          >
            {loadingReachout ? "Crafting reachout..." : "Suggest Reachout"}
          </button>
          <button
            onClick={handleSuggestGift}
            disabled={anyLoading}
            className="flex-1 py-2 px-4 bg-purple-600 text-white rounded-lg font-medium disabled:opacity-50 hover:bg-purple-700 transition-colors"
          >
            {loadingGift ? "Analyzing..." : "Suggest Gift"}
          </button>
        </div>
        {replyError && <p className="mt-2 text-sm text-red-600">{replyError}</p>}

        {/* Suggestion bubble */}
        {suggestion && (
          <div className={`mb-2 ${suggestionType === "gift" ? "" : "flex justify-end"}`}>
            <div className={suggestionType === "gift" ? "" : "max-w-[75%]"}>
              <p className={`text-xs mb-1 ${suggestionType === "gift" ? "text-purple-700" : "text-green-700 text-right"}`}>{suggestionLabel}</p>
              <div className={`px-3 py-2 rounded-2xl text-sm ${
                suggestionType === "gift"
                  ? "bg-purple-50 border border-purple-200 text-purple-900"
                  : "bg-green-100 border border-green-300 text-green-900 rounded-br-sm"
              }`}>
                <span className={suggestionType === "gift" ? "whitespace-pre-wrap" : ""}>
                  {suggestion}
                </span>
              </div>
            </div>
          </div>
        )}

        {/* Debug: collapsible prompt viewer */}
        {debugSystemPrompt && debugUserPrompt && (
          <details className="mb-2 text-xs">
            <summary className="cursor-pointer text-gray-400 hover:text-gray-600 select-none">
              Debug: View prompts
            </summary>
            <div className="mt-2 space-y-2">
              <div>
                <p className="font-semibold text-gray-500 mb-1">System Prompt</p>
                <pre className="bg-gray-100 rounded p-2 whitespace-pre-wrap text-gray-700 overflow-x-auto max-h-60 overflow-y-auto">
                  {debugSystemPrompt}
                </pre>
              </div>
              <div>
                <p className="font-semibold text-gray-500 mb-1">User Prompt</p>
                <pre className="bg-gray-100 rounded p-2 whitespace-pre-wrap text-gray-700 overflow-x-auto max-h-96 overflow-y-auto">
                  {debugUserPrompt}
                </pre>
              </div>
            </div>
          </details>
        )}

        {/* Insights panel — shown inline on mobile */}
        {!hideReplySuggestion && (
          <InsightsPanel handleId={id} />
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
