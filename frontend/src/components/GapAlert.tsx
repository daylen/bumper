import { useNavigate } from "react-router-dom";

interface Props {
  handleId: number;
  phoneOrEmail: string;
  medianIntervalDays: number;
  currentGapDays: number;
  gapRatio: number;
  displayName?: string | null;
}

export default function GapAlert({
  handleId,
  phoneOrEmail,
  medianIntervalDays,
  currentGapDays,
  gapRatio,
  displayName,
}: Props) {
  const navigate = useNavigate();
  return (
    <button
      onClick={() => navigate(`/conversation/${handleId}`)}
      className="w-full flex items-center gap-3 p-3 bg-amber-50 border border-amber-200 rounded-lg text-left hover:bg-amber-100 transition-colors"
    >
      <div className="flex-1 min-w-0">
        <p className="font-medium truncate">{displayName ?? phoneOrEmail}</p>
        <p className="text-sm text-gray-600">
          Usually every {medianIntervalDays.toFixed(1)}d — silent for{" "}
          {currentGapDays.toFixed(1)}d ({gapRatio.toFixed(1)}x)
        </p>
      </div>
      <span className="text-amber-600 font-bold text-sm">{gapRatio.toFixed(1)}x</span>
    </button>
  );
}
