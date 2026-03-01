import { useState } from "react";
import { apiFetch } from "../api";

interface Props {
  handleId: number;
  onSuggestion?: () => void;
}

export default function ReplySuggestion({ handleId, onSuggestion }: Props) {
  const [suggestion, setSuggestion] = useState<string | null>(null);
  const [suggestionType, setSuggestionType] = useState<"reply" | "reachout">("reply");
  const [insights, setInsights] = useState<string | null>(null);
  const [insightsStale, setInsightsStale] = useState(false);
  const [loadingReply, setLoadingReply] = useState(false);
  const [loadingReachout, setLoadingReachout] = useState(false);
  const [loadingInsights, setLoadingInsights] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSuggest(reachout: boolean) {
    const setLoading = reachout ? setLoadingReachout : setLoadingReply;
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ suggestion: string }>(
        `/api/friends/${handleId}/suggest-reply?reachout=${reachout}`,
        { method: "POST" }
      );
      setSuggestion(res.suggestion);
      setSuggestionType(reachout ? "reachout" : "reply");
      setTimeout(() => onSuggestion?.(), 0);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function fetchInsights(refresh: boolean) {
    setLoadingInsights(true);
    setError(null);
    try {
      const res = await apiFetch<{ insights: string; stale: boolean }>(
        `/api/friends/${handleId}/insights?refresh=${refresh}`,
        { method: "POST" }
      );
      setInsights(res.insights);
      setInsightsStale(res.stale);
      setTimeout(() => onSuggestion?.(), 0);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoadingInsights(false);
    }
  }

  const anyLoading = loadingReply || loadingReachout || loadingInsights;
  const resultLabel = suggestionType === "reachout" ? "Suggested reachout:" : "Suggested reply:";

  return (
    <div className="mt-4">
      <div className="flex gap-2">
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
          onClick={() => fetchInsights(false)}
          disabled={anyLoading}
          className="flex-1 py-2 px-4 bg-purple-600 text-white rounded-lg font-medium disabled:opacity-50 hover:bg-purple-700 transition-colors"
        >
          {loadingInsights ? "Analyzing..." : "Insights"}
        </button>
      </div>
      {suggestion && (
        <div className="mt-3 p-3 bg-blue-50 border border-blue-200 rounded-lg">
          <p className="text-sm text-gray-500 mb-1">{resultLabel}</p>
          <p className="text-gray-900">{suggestion}</p>
        </div>
      )}
      {insights && (
        <div className="mt-3 p-4 bg-purple-50 border border-purple-200 rounded-lg">
          {insightsStale && (
            <div className="flex items-center justify-between mb-3 pb-2 border-b border-purple-200">
              <p className="text-xs text-amber-700 font-medium">
                New messages since this was generated
              </p>
              <button
                onClick={() => fetchInsights(true)}
                disabled={loadingInsights}
                className="text-xs text-purple-700 font-medium hover:underline disabled:opacity-50"
              >
                {loadingInsights ? "Refreshing..." : "Refresh"}
              </button>
            </div>
          )}
          <div
            className="text-sm text-gray-900 [&_h1]:text-base [&_h1]:font-bold [&_h1]:text-purple-900 [&_h1]:mt-3 [&_h1]:mb-1 [&_h2]:text-sm [&_h2]:font-bold [&_h2]:text-purple-900 [&_h2]:mt-3 [&_h2]:mb-1 [&_h3]:text-sm [&_h3]:font-semibold [&_h3]:text-purple-900 [&_h3]:mt-3 [&_h3]:mb-1 [&_p]:my-1 [&_h2:first-child]:mt-0 [&_h1:first-child]:mt-0"
            dangerouslySetInnerHTML={{ __html: markdownToHtml(insights) }}
          />
        </div>
      )}
      {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
    </div>
  );
}

function markdownToHtml(md: string): string {
  return md
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/\n\n/g, '</p><p>')
    .replace(/\n/g, '<br>')
    .replace(/^/, '<p>')
    .replace(/$/, '</p>');
}
