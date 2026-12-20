import type { RouteResult } from "../../api/types";
import { formatDuration, formatLocalTime } from "../../lib/format";
import { getRouteColor } from "../../lib/risk";
import { RiskBar } from "./RiskBar";

interface RouteCardProps {
  route: RouteResult;
  isSelected: boolean;
  onSelect: () => void;
  onHover: (hovering: boolean) => void;
}

const CHIP_STYLES: Record<string, string> = {
  Recommended: "bg-emerald-100 text-emerald-800 border-emerald-200",
  Fastest: "bg-blue-100 text-blue-800 border-blue-200",
  Safest: "bg-teal-100 text-teal-800 border-teal-200",
};

export function RouteCard({ route, isSelected, onSelect, onHover }: RouteCardProps) {
  const destOffset = route.checkpoints[route.checkpoints.length - 1]?.utc_offset_seconds ?? 0;
  const color = getRouteColor(route.id);

  return (
    <button
      type="button"
      onClick={onSelect}
      onMouseEnter={() => onHover(true)}
      onMouseLeave={() => onHover(false)}
      aria-pressed={isSelected}
      className={`w-full rounded-xl border p-3 text-left transition focus:outline-none focus:ring-2 focus:ring-blue-400 ${
        isSelected
          ? "border-blue-500 bg-blue-50/50 shadow-sm"
          : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50/60"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span
            className="inline-block h-3 w-3 shrink-0 rounded-full"
            style={{ backgroundColor: color }}
            aria-hidden="true"
          />
          <div className="min-w-0">
            <div className="text-sm font-bold text-slate-900 truncate">
              {route.id.replace("route-", "Route ")}
            </div>
            <div className="text-[11px] text-slate-500 truncate">{route.summary}</div>
          </div>
        </div>
        <div className="text-right shrink-0">
          <div className="text-sm font-bold text-slate-900">
            {formatDuration(route.metrics.duration_s)}
          </div>
          <div className="text-[11px] text-slate-500">
            {route.metrics.distance_mi.toFixed(0)} mi
          </div>
        </div>
      </div>

      {route.labels.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {route.labels.map((lbl) => (
            <span
              key={lbl}
              className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                CHIP_STYLES[lbl] ?? "bg-slate-100 text-slate-700 border-slate-200"
              }`}
            >
              {lbl}
            </span>
          ))}
        </div>
      )}

      <div className="mt-2.5">
        <RiskBar
          milesByLevel={route.metrics.miles_by_level}
          unknownMiles={route.metrics.unknown_miles}
          totalMiles={route.metrics.distance_mi}
        />
      </div>

      <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
        <span>ETA: {formatLocalTime(route.metrics.arrival_utc, destOffset)}</span>
        <span className="font-semibold text-slate-700">
          Avg risk: {route.metrics.avg_risk.toFixed(2)}
        </span>
      </div>
    </button>
  );
}
