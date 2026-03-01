import { useNavigate, useSearchParams } from "react-router-dom";

interface Props {
  rank: number;
  handleId: number;
  phoneOrEmail: string;
  messageCount: number;
  displayName?: string | null;
  lastMessageFromMe?: boolean | null;
  lastMessageTimestamp?: number | null;
  selected?: boolean;
}

function urgencyColor(unix: number): string {
  const diffHr = (Date.now() - unix * 1000) / 3600000;
  if (diffHr < 24) return "text-gray-400";
  if (diffHr < 48) return "text-yellow-500";
  if (diffHr < 168) return "text-orange-500";
  return "text-red-500";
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

export default function FriendCard({
  rank,
  handleId,
  phoneOrEmail,
  messageCount,
  displayName,
  lastMessageFromMe,
  lastMessageTimestamp,
  selected,
}: Props) {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  return (
    <button
      onClick={() => {
        const range = searchParams.get("range");
        const qs = range ? `?range=${range}` : "";
        navigate(`/conversation/${handleId}${qs}`);
      }}
      className={`w-full flex items-center gap-3 p-3 rounded-lg shadow-sm hover:shadow-md transition-shadow text-left ${
        selected ? "bg-blue-50 border-l-2 border-blue-500" : "bg-white"
      }`}
    >
      <span className="text-lg font-bold text-gray-400 w-8 text-right">
        {rank}
      </span>
      <div className="flex-1 min-w-0">
        <p className="font-medium truncate">{displayName ?? phoneOrEmail}</p>
        <p className="text-sm text-gray-500">
          {messageCount} messages
          {lastMessageFromMe !== null && lastMessageFromMe !== undefined && (
            <span className={lastMessageTimestamp != null ? urgencyColor(lastMessageTimestamp) : "text-gray-400"}>
              {" \u00b7 "}
              {lastMessageFromMe ? "You" : "They"} replied{" "}
              {lastMessageTimestamp != null ? timeAgo(lastMessageTimestamp) : ""}
            </span>
          )}
        </p>
      </div>
      <span className="text-gray-400">&rsaquo;</span>
    </button>
  );
}
