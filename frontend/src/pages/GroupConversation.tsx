import { useEffect, useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { apiFetch } from "../api";
import AuthImage from "../components/AuthImage";

interface Reaction {
  emoji: string;
  from_me: boolean;
}

interface MessageAttachment {
  id: number;
  mime_type: string | null;
  name: string | null;
}

interface GroupMessage {
  text: string | null;
  is_from_me: boolean;
  handle_id: number | null;
  sender_name: string | null;
  timestamp: number;
  reactions?: Reaction[];
  attachments?: MessageAttachment[];
}

interface GroupStats {
  chat_id: number;
  display_name: string | null;
  total_messages: number;
  sent_by_me: number;
}

// Consistent color assignment by handle_id
const SENDER_COLORS = [
  "bg-green-200 text-green-900",
  "bg-orange-200 text-orange-900",
  "bg-pink-200 text-pink-900",
  "bg-teal-200 text-teal-900",
  "bg-yellow-200 text-yellow-900",
  "bg-indigo-200 text-indigo-900",
  "bg-red-200 text-red-900",
  "bg-cyan-200 text-cyan-900",
];

function getSenderColor(handleId: number | null): string {
  if (handleId == null) return "bg-gray-200 text-gray-900";
  return SENDER_COLORS[Math.abs(handleId) % SENDER_COLORS.length];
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
  return (
    date.toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
      ...(sameYear ? {} : { year: "numeric" }),
    }) +
    " " +
    date.toLocaleTimeString(undefined, {
      hour: "numeric",
      minute: "2-digit",
    })
  );
}

function shouldShowTimestamp(messages: GroupMessage[], index: number): boolean {
  if (index === 0) return true;
  const prev = messages[index - 1].timestamp;
  const curr = messages[index].timestamp;
  return curr - prev > 3600;
}

function shouldShowSenderLabel(messages: GroupMessage[], index: number): boolean {
  if (index === 0) return true;
  const prev = messages[index - 1];
  const curr = messages[index];
  if (curr.is_from_me !== prev.is_from_me) return true;
  if (curr.handle_id !== prev.handle_id) return true;
  // Also show after timestamp breaks
  return curr.timestamp - prev.timestamp > 3600;
}

interface GroupConversationProps {
  chatIdOverride?: number;
  hideBackButton?: boolean;
  className?: string;
}

export default function GroupConversation({
  chatIdOverride,
  hideBackButton,
  className,
}: GroupConversationProps = {}) {
  const { chatId: paramChatId } = useParams<{ chatId: string }>();
  const navigate = useNavigate();
  const id = chatIdOverride ?? Number(paramChatId);
  const bottomRef = useRef<HTMLDivElement>(null);

  const [messages, setMessages] = useState<GroupMessage[]>([]);
  const [stats, setStats] = useState<GroupStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiFetch<GroupMessage[]>(`/api/groups/${id}/conversation?limit=50`),
      apiFetch<GroupStats>(`/api/groups/${id}/stats`),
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

  if (loading) {
    return (
      <div className={className ?? "max-w-lg mx-auto px-4 py-6"}>
        <p className="text-gray-500 text-sm">Loading...</p>
      </div>
    );
  }

  const pct =
    stats && stats.total_messages > 0
      ? Math.round((stats.sent_by_me / stats.total_messages) * 100)
      : 0;

  return (
    <div
      className={`${className ?? "max-w-lg mx-auto"} flex flex-col h-[calc(100vh-49px)]`}
    >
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
            <h2 className="text-lg font-semibold">
              {stats.display_name || `Group ${stats.chat_id}`}
            </h2>
            <p className="text-sm text-gray-500">
              {stats.total_messages} total messages · Your participation: {pct}%
            </p>
          </div>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-4">
        <div className="space-y-1">
          {messages.map((m, i) => (
            <div
              key={i}
              className={m.reactions && m.reactions.length > 0 ? "mb-4" : ""}
            >
              {shouldShowTimestamp(messages, i) && (
                <p className="text-center text-xs text-gray-400 my-3">
                  {formatTimestamp(m.timestamp)}
                </p>
              )}
              {shouldShowSenderLabel(messages, i) && (
                <p
                  className={`text-xs font-medium mt-2 mb-0.5 ${
                    m.is_from_me ? "text-right text-blue-600" : "text-left text-gray-500"
                  }`}
                >
                  {m.sender_name || (m.is_from_me ? "Me" : "Unknown")}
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
                                : `${getSenderColor(m.handle_id)} rounded-bl-sm`
                            }`}
                          >
                            {att.mime_type?.startsWith("video/")
                              ? "\uD83C\uDFA5 "
                              : att.mime_type?.startsWith("audio/")
                                ? "\uD83C\uDFA4 "
                                : "\uD83D\uDCCE "}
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
                          : `${getSenderColor(m.handle_id)} rounded-bl-sm`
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
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
