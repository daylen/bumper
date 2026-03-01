import { useEffect, useState } from "react";
import { apiFetch } from "../api";

interface Props {
  handleId: number;
}

export default function InsightsPanel({ handleId }: Props) {
  const [insights, setInsights] = useState<string | null>(null);
  const [insightsStale, setInsightsStale] = useState(false);
  const [loadingInsights, setLoadingInsights] = useState(false);
  const [initialLoading, setInitialLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Auto-load cached insights on mount
  useEffect(() => {
    setInitialLoading(true);
    apiFetch<{ insights: string | null; stale: boolean }>(
      `/api/friends/${handleId}/insights`
    )
      .then((res) => {
        setInsights(res.insights);
        setInsightsStale(res.stale);
      })
      .catch(() => {
        // Silently fail — user can manually generate
      })
      .finally(() => setInitialLoading(false));
  }, [handleId]);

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
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoadingInsights(false);
    }
  }

  if (initialLoading) {
    return (
      <div className="mt-4">
        <p className="text-gray-400 text-sm">Loading...</p>
      </div>
    );
  }

  return (
    <div className="mt-4">
      {!insights && (
        <button
          onClick={() => fetchInsights(false)}
          disabled={loadingInsights}
          className="w-full py-2 px-4 bg-purple-600 text-white rounded-lg font-medium disabled:opacity-50 hover:bg-purple-700 transition-colors"
        >
          {loadingInsights ? "Analyzing..." : "Insights"}
        </button>
      )}
      {insights && (
        <div className="p-4 bg-purple-50 border border-purple-200 rounded-lg">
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
    .replace(/^### (.+)$/gm, "<h3>$1</h3>")
    .replace(/^## (.+)$/gm, "<h2>$1</h2>")
    .replace(/^# (.+)$/gm, "<h1>$1</h1>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/\n\n/g, "</p><p>")
    .replace(/\n/g, "<br>")
    .replace(/^/, "<p>")
    .replace(/$/, "</p>");
}
