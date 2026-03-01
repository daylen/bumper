import { useEffect, useState } from "react";
import { apiFetch } from "../api";

interface Participant {
  handle_id: number | null;
  phone_or_email: string | null;
  display_name: string | null;
  message_count: number;
}

interface GroupStats {
  chat_id: number;
  display_name: string | null;
  total_messages: number;
  sent_by_me: number;
  first_message: number;
  last_message: number;
  participants: Participant[];
}

function formatDate(unix: number): string {
  return new Date(unix * 1000).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export default function GroupStatsPanel({ chatId }: { chatId: number }) {
  const [stats, setStats] = useState<GroupStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiFetch<GroupStats>(`/api/groups/${chatId}/stats`)
      .then(setStats)
      .finally(() => setLoading(false));
  }, [chatId]);

  if (loading) {
    return <p className="text-gray-500 text-sm">Loading stats...</p>;
  }

  if (!stats) {
    return <p className="text-gray-500 text-sm">No stats available.</p>;
  }

  const myPct =
    stats.total_messages > 0
      ? Math.round((stats.sent_by_me / stats.total_messages) * 100)
      : 0;

  // Received messages (total minus sent_by_me) for computing participant %
  const receivedTotal = stats.total_messages - stats.sent_by_me;

  return (
    <div className="space-y-4">
      <div>
        <h3 className="font-semibold text-sm mb-2">Group Stats</h3>
        <div className="text-sm text-gray-600 space-y-1">
          <p>{stats.total_messages} total messages</p>
          <p>
            First: {formatDate(stats.first_message)} · Last:{" "}
            {formatDate(stats.last_message)}
          </p>
        </div>
      </div>

      <div>
        <h3 className="font-semibold text-sm mb-2">Participation</h3>
        <div className="space-y-2">
          {/* Show "Me" first */}
          <div className="flex items-center justify-between text-sm">
            <span className="font-medium text-blue-600 truncate">Me</span>
            <span className="text-gray-500 ml-2 shrink-0">
              {stats.sent_by_me} ({myPct}%)
            </span>
          </div>
          {/* Then other participants */}
          {stats.participants.map((p, i) => {
            const pPct =
              receivedTotal > 0
                ? Math.round((p.message_count / stats.total_messages) * 100)
                : 0;
            return (
              <div key={i} className="flex items-center justify-between text-sm">
                <span className="truncate">
                  {p.display_name || p.phone_or_email || "Unknown"}
                </span>
                <span className="text-gray-500 ml-2 shrink-0">
                  {p.message_count} ({pPct}%)
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
