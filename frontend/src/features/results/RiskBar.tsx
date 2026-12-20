import type { RiskLevelKey } from "../../api/types";
import { RISK_COLORS, RISK_LABELS, RISK_ORDER } from "../../lib/risk";

interface RiskBarProps {
  milesByLevel: Record<Exclude<RiskLevelKey, "unknown">, number>;
  unknownMiles: number;
  totalMiles: number;
}

export function RiskBar({ milesByLevel, unknownMiles, totalMiles }: RiskBarProps) {
  const denom = Math.max(totalMiles, 0.1);
  const segments = [
    ...RISK_ORDER.map((level) => ({
      level,
      miles: milesByLevel[level] ?? 0,
    })),
    ...(unknownMiles > 0 ? [{ level: "unknown" as RiskLevelKey, miles: unknownMiles }] : []),
  ].filter((s) => s.miles > 0);

  return (
    <div className="space-y-1">
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
        {segments.map((seg) => (
          <div
            key={seg.level}
            title={`${RISK_LABELS[seg.level]}: ${seg.miles.toFixed(1)} mi`}
            className={seg.level === "no_travel" ? "badge-no-travel" : ""}
            style={{
              width: `${(seg.miles / denom) * 100}%`,
              backgroundColor: seg.level === "no_travel" ? undefined : RISK_COLORS[seg.level],
            }}
          />
        ))}
      </div>
      <div className="flex flex-wrap gap-x-2.5 gap-y-0.5 text-[11px] text-slate-600">
        {segments.map((seg) => (
          <span key={seg.level} className="inline-flex items-center gap-1">
            <span
              className="inline-block h-2 w-2 rounded-full"
              style={{ backgroundColor: RISK_COLORS[seg.level] }}
              aria-hidden="true"
            />
            {RISK_LABELS[seg.level]} {seg.miles.toFixed(0)} mi
          </span>
        ))}
      </div>
    </div>
  );
}
