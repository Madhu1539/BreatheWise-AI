interface AQIBadgeProps {
  naqi: number;
  label?: string;
  size?: "sm" | "lg";
}

const AQI_STAGES = [
  { max: 50, label: "Good", color: "bg-emerald-500", text: "text-white" },
  { max: 100, label: "Satisfactory", color: "bg-green-500", text: "text-white" },
  { max: 200, label: "Moderate", color: "bg-yellow-400", text: "text-gray-900" },
  { max: 300, label: "Poor", color: "bg-orange-500", text: "text-white" },
  { max: 400, label: "Very Poor", color: "bg-red-600", text: "text-white" },
  { max: Infinity, label: "Severe", color: "bg-purple-800", text: "text-white" },
];

export function getAQIStage(naqi: number) {
  return AQI_STAGES.find((s) => naqi <= s.max) || AQI_STAGES[AQI_STAGES.length - 1];
}

export default function AQIBadge({ naqi, label, size = "sm" }: AQIBadgeProps) {
  const stage = getAQIStage(naqi);
  const pad = size === "lg" ? "px-4 py-1.5 text-sm" : "px-2.5 py-0.5 text-xs";
  return (
    <span className={`inline-block font-semibold rounded-full ${pad} ${stage.color} ${stage.text}`}>
      {label || stage.label}
    </span>
  );
}
