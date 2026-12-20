import type { Checkpoint } from "../../api/types";
import { RiskBadge } from "../../components/RiskBadge";
import { formatLocalTime } from "../../lib/format";

interface CheckpointListProps {
  checkpoints: Checkpoint[];
  selectedIndex: number | null;
  onSelect: (index: number) => void;
}

export function CheckpointList({ checkpoints, selectedIndex, onSelect }: CheckpointListProps) {
  return (
    <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
      {checkpoints.map((cp) => {
        const level = cp.risk?.level ?? "unknown";
        const isSelected = selectedIndex === cp.index;
        return (
          <button
            key={cp.index}
            type="button"
            onClick={() => onSelect(cp.index)}
            className={`w-full px-3 py-2 text-left transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-inset focus:ring-blue-400 ${
              isSelected ? "bg-blue-50/70" : ""
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <span className="text-xs font-bold text-slate-900">
                  Mile {cp.mile_marker}
                </span>
                <span className="ml-2 text-[11px] text-slate-500">
                  {formatLocalTime(cp.eta_utc, cp.utc_offset_seconds)}
                </span>
              </div>
              <RiskBadge level={level} compact />
            </div>
            {cp.weather ? (
              <div className="mt-1 flex flex-wrap gap-x-3 text-[11px] text-slate-600 tabular-nums">
                <span>Wind {cp.weather.wind_mph.toFixed(1)} mph</span>
                <span>Rain {cp.weather.rain_in_hr.toFixed(2)} in/h</span>
                <span>Snow {cp.weather.snow_in_hr.toFixed(2)} in/h</span>
                {cp.weather.temp_f !== null && <span>{Math.round(cp.weather.temp_f)}°F</span>}
              </div>
            ) : (
              <div className="mt-1 text-[11px] text-slate-400">
                Forecast unavailable beyond horizon
              </div>
            )}
          </button>
        );
      })}
    </div>
  );
}
