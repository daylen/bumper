import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { apiFetch } from "../api";
import TimeRangeSelector from "../components/TimeRangeSelector";
import FriendCard from "../components/FriendCard";
import GroupChatCard from "../components/GroupChatCard";
import GapAlertCard from "../components/GapAlert";
import SearchBox from "../components/SearchBox";

interface Friend {
  handle_id: number;
  phone_or_email: string;
  message_count: number;
  display_name: string | null;
  last_message_from_me: boolean | null;
  last_message_timestamp: number | null;
}

interface Gap {
  handle_id: number;
  phone_or_email: string;
  median_interval_days: number;
  current_gap_days: number;
  gap_ratio: number;
  display_name: string | null;
}

interface GroupChat {
  chat_id: number;
  display_name: string | null;
  chat_identifier: string | null;
  total_messages: number;
  sent_by_me: number;
  last_message_timestamp: number | null;
}

interface DashboardProps {
  className?: string;
  selectedHandleId?: number;
  selectedChatId?: number;
}

export default function Dashboard({ className, selectedHandleId, selectedChatId }: DashboardProps = {}) {
  const [searchParams, setSearchParams] = useSearchParams();
  const range = searchParams.get("range") || "30d";
  const setRange = (r: string) => setSearchParams({ range: r });
  const [friends, setFriends] = useState<Friend[]>([]);
  const [groups, setGroups] = useState<GroupChat[]>([]);
  const [gaps, setGaps] = useState<Gap[]>([]);
  const [loadingFriends, setLoadingFriends] = useState(true);
  const [loadingGroups, setLoadingGroups] = useState(true);
  const [loadingGaps, setLoadingGaps] = useState(true);

  useEffect(() => {
    setLoadingFriends(true);
    apiFetch<Friend[]>(`/api/friends/top?range=${range}&limit=20`)
      .then(setFriends)
      .finally(() => setLoadingFriends(false));
  }, [range]);

  useEffect(() => {
    setLoadingGroups(true);
    apiFetch<GroupChat[]>(`/api/groups?range=${range}&limit=20`)
      .then(setGroups)
      .finally(() => setLoadingGroups(false));
  }, [range]);

  useEffect(() => {
    apiFetch<Gap[]>("/api/friends/gaps")
      .then(setGaps)
      .finally(() => setLoadingGaps(false));
  }, []);

  return (
    <div className={className ?? "max-w-lg mx-auto px-4 py-6 space-y-6"}>
      <SearchBox />
      <section>
        <h2 className="text-lg font-semibold mb-3">Top Friends</h2>
        <TimeRangeSelector selected={range} onChange={setRange} />
        <div className="mt-3 space-y-2">
          {loadingFriends ? (
            <p className="text-gray-500 text-sm">Loading...</p>
          ) : friends.length === 0 ? (
            <p className="text-gray-500 text-sm">No messages found.</p>
          ) : (
            friends.map((f, i) => (
              <FriendCard
                key={f.handle_id}
                rank={i + 1}
                handleId={f.handle_id}
                phoneOrEmail={f.phone_or_email}
                messageCount={f.message_count}
                displayName={f.display_name}
                lastMessageFromMe={f.last_message_from_me}
                lastMessageTimestamp={f.last_message_timestamp}
                selected={selectedHandleId === f.handle_id}
              />
            ))
          )}
        </div>
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-3">Group Chats</h2>
        <div className="space-y-2">
          {loadingGroups ? (
            <p className="text-gray-500 text-sm">Loading...</p>
          ) : groups.length === 0 ? (
            <p className="text-gray-500 text-sm">No group chats found.</p>
          ) : (
            groups.map((g, i) => (
              <GroupChatCard
                key={g.chat_id}
                rank={i + 1}
                chatId={g.chat_id}
                displayName={g.display_name}
                chatIdentifier={g.chat_identifier}
                totalMessages={g.total_messages}
                sentByMe={g.sent_by_me}
                lastMessageTimestamp={g.last_message_timestamp}
                selected={selectedChatId === g.chat_id}
              />
            ))
          )}
        </div>
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-3">Gap Alerts</h2>
        <div className="space-y-2">
          {loadingGaps ? (
            <p className="text-gray-500 text-sm">Loading...</p>
          ) : gaps.length === 0 ? (
            <p className="text-gray-500 text-sm">No gaps detected.</p>
          ) : (
            gaps.map((g) => (
              <GapAlertCard
                key={g.handle_id}
                handleId={g.handle_id}
                phoneOrEmail={g.phone_or_email}
                medianIntervalDays={g.median_interval_days}
                currentGapDays={g.current_gap_days}
                gapRatio={g.gap_ratio}
                displayName={g.display_name}
              />
            ))
          )}
        </div>
      </section>
    </div>
  );
}
