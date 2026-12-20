import type { RiskLevelKey } from "../api/types";
import { RISK_COLORS, RISK_LABELS } from "../lib/risk";

interface RiskBadgeProps {
  level: RiskLevelKey;
  compact?: boolean;
}

export function RiskBadge({ level, compact = false }: RiskBadgeProps) {
  const isNoTravel = level === "no_travel";
  const textColor = level === "moderate" ? "#1E293B" : "#FFFFFF";

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full font-semibold tracking-tight whitespace-nowrap ${
        compact ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-0.5 text-xs"
      } ${isNoTravel ? "badge-no-travel" : ""}`}
      style={{
        backgroundColor: isNoTravel ? undefined : RISK_COLORS[level],
        color: textColor,
      }}
    >
      <span
        className="inline-block h-1.5 w-1.5 rounded-full bg-current opacity-85"
        aria-hidden="true"
      />
      {RISK_LABELS[level]}
    </span>
  );
}
