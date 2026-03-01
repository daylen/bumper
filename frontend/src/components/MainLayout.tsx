import { useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import Dashboard from "../pages/Dashboard";
import Conversation from "../pages/Conversation";
import GroupConversation from "../pages/GroupConversation";
import InsightsPanel from "./InsightsPanel";
import GroupStatsPanel from "./GroupStatsPanel";

const LEFT_DEFAULT = 320;
const RIGHT_DEFAULT = 360;
const LEFT_MIN = 200;
const LEFT_MAX = 500;
const RIGHT_MIN = 250;
const RIGHT_MAX = 500;

const LS_LEFT = "panel-left-width";
const LS_RIGHT = "panel-right-width";

function clamp(value: number, min: number, max: number) {
  return Math.max(min, Math.min(max, value));
}

function ResizeHandle({ onDrag }: { onDrag: (delta: number) => void }) {
  const [dragging, setDragging] = useState(false);
  const startX = useRef(0);

  const onMouseDown = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      startX.current = e.clientX;
      setDragging(true);

      const onMouseMove = (ev: MouseEvent) => {
        const delta = ev.clientX - startX.current;
        startX.current = ev.clientX;
        onDrag(delta);
      };

      const onMouseUp = () => {
        setDragging(false);
        window.removeEventListener("mousemove", onMouseMove);
        window.removeEventListener("mouseup", onMouseUp);
      };

      window.addEventListener("mousemove", onMouseMove);
      window.addEventListener("mouseup", onMouseUp);
    },
    [onDrag],
  );

  return (
    <div
      onMouseDown={onMouseDown}
      className={`w-1.5 shrink-0 cursor-col-resize transition-colors ${
        dragging ? "bg-blue-400" : "bg-gray-200 hover:bg-blue-300"
      }`}
    />
  );
}

export default function MainLayout() {
  const { handleId, chatId } = useParams<{ handleId: string; chatId: string }>();
  const id = handleId ? Number(handleId) : undefined;
  const groupId = chatId ? Number(chatId) : undefined;

  const [leftWidth, setLeftWidth] = useState(() => {
    const stored = localStorage.getItem(LS_LEFT);
    return stored ? clamp(Number(stored), LEFT_MIN, LEFT_MAX) : LEFT_DEFAULT;
  });

  const [rightWidth, setRightWidth] = useState(() => {
    const stored = localStorage.getItem(LS_RIGHT);
    return stored
      ? clamp(Number(stored), RIGHT_MIN, RIGHT_MAX)
      : RIGHT_DEFAULT;
  });

  // Persist on change (debounced by the fact we only save rounded values)
  useEffect(() => {
    localStorage.setItem(LS_LEFT, String(Math.round(leftWidth)));
  }, [leftWidth]);

  useEffect(() => {
    localStorage.setItem(LS_RIGHT, String(Math.round(rightWidth)));
  }, [rightWidth]);

  const onLeftDrag = useCallback((delta: number) => {
    setLeftWidth((w) => clamp(w + delta, LEFT_MIN, LEFT_MAX));
  }, []);

  const onRightDrag = useCallback((delta: number) => {
    setRightWidth((w) => clamp(w - delta, RIGHT_MIN, RIGHT_MAX));
  }, []);

  return (
    <>
      {/* Mobile layout: show one page at a time */}
      <div className="lg:hidden">
        {groupId ? <GroupConversation /> : id ? <Conversation /> : <Dashboard />}
      </div>

      {/* Desktop layout: 3-column grid */}
      <div className="hidden lg:flex h-[calc(100vh-49px)]">
        {/* Left column: Dashboard */}
        <div
          className="shrink-0 overflow-y-auto border-r border-gray-200 px-4 py-6 space-y-6"
          style={{ width: leftWidth }}
        >
          <Dashboard className="space-y-6" selectedHandleId={id} selectedChatId={groupId} />
        </div>

        <ResizeHandle onDrag={onLeftDrag} />

        {/* Middle column: Conversation */}
        <div className="flex-1 min-w-0">
          {groupId ? (
            <GroupConversation
              chatIdOverride={groupId}
              hideBackButton
              className=""
            />
          ) : id ? (
            <Conversation
              handleIdOverride={id}
              hideBackButton
              hideReplySuggestion
              className=""
            />
          ) : (
            <div className="flex items-center justify-center h-full text-gray-400">
              Select a conversation
            </div>
          )}
        </div>

        <ResizeHandle onDrag={onRightDrag} />

        {/* Right column: Reply/Insights or Group Stats */}
        <div
          className="shrink-0 overflow-y-auto border-l border-gray-200 p-4"
          style={{ width: rightWidth }}
        >
          {groupId ? (
            <GroupStatsPanel key={groupId} chatId={groupId} />
          ) : id ? (
            <InsightsPanel key={id} handleId={id} />
          ) : (
            <div className="flex items-center justify-center h-full text-gray-400 text-sm">
              Select a conversation to see suggestions
            </div>
          )}
        </div>
      </div>
    </>
  );
}
