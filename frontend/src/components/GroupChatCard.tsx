import { useNavigate, useSearchParams } from "react-router-dom";

interface Props {
  rank: number;
  chatId: number;
  displayName: string | null;
  chatIdentifier: string | null;
  totalMessages: number;
  sentByMe: number;
  lastMessageTimestamp: number | null;
  selected?: boolean;
}

function timeAgo(unix: number): string {
  const diffSec = Math.floor((Date.now() - unix * 1000) / 1000);
  if (diffSec < 60) return "just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDays = Math.floor(diffHr / 24);
  if (diffDays < 30) return `${diffDays}d ago`;
  const diffMonths = Math.floor(diffDays / 30);
  if (diffMonths < 12) return `${diffMonths}mo ago`;
  const diffYears = Math.floor(diffDays / 365);
  return `${diffYears}y ago`;
}

export default function GroupChatCard({
  rank,
  chatId,
  displayName,
  chatIdentifier,
  totalMessages,
  sentByMe,
  lastMessageTimestamp,
  selected,
}: Props) {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const pct = totalMessages > 0 ? Math.round((sentByMe / totalMessages) * 100) : 0;

  return (
    <button
      onClick={() => {
        const range = searchParams.get("range");
        const qs = range ? `?range=${range}` : "";
        navigate(`/group/${chatId}${qs}`);
      }}
      className={`w-full flex items-center gap-3 p-3 rounded-lg shadow-sm hover:shadow-md transition-shadow text-left ${
        selected ? "bg-purple-50 border-l-2 border-purple-500" : "bg-white"
      }`}
    >
      <span className="text-lg font-bold text-gray-400 w-8 text-right">
        {rank}
      </span>
      <div className="flex-1 min-w-0">
        <p className="font-medium truncate">{displayName || chatIdentifier || `Group ${chatId}`}</p>
        <p className="text-sm text-gray-500">
          {totalMessages} messages · You: {pct}%
          {lastMessageTimestamp != null && (
            <span className="text-gray-400">
              {" · "}
              {timeAgo(lastMessageTimestamp)}
            </span>
          )}
        </p>
      </div>
      <span className="text-gray-400">&rsaquo;</span>
    </button>
  );
}
