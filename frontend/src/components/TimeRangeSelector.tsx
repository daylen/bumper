const ranges = [
  { label: "7d", value: "7d" },
  { label: "30d", value: "30d" },
  { label: "90d", value: "90d" },
  { label: "365d", value: "365d" },
  { label: "730d", value: "730d" },
  { label: "All", value: "all" },
];

interface Props {
  selected: string;
  onChange: (value: string) => void;
}

export default function TimeRangeSelector({ selected, onChange }: Props) {
  return (
    <div className="flex gap-2 flex-wrap">
      {ranges.map((r) => (
        <button
          key={r.value}
          onClick={() => onChange(r.value)}
          className={`px-3 py-1 rounded-full text-sm font-medium transition-colors ${
            selected === r.value
              ? "bg-blue-600 text-white"
              : "bg-gray-200 text-gray-700 hover:bg-gray-300"
          }`}
        >
          {r.label}
        </button>
      ))}
    </div>
  );
}
