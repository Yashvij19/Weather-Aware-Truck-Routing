import { Pause, Play } from "lucide-react";
import { useEffect } from "react";
import type { HeatmapMetric } from "../../api/types";
import { formatLocalTime } from "../../lib/format";
import { useUiStore } from "../../state/store";

interface HeatmapControlsProps {
  startUtc: string;
  originOffsetSeconds: number;
}

const METRICS: { id: HeatmapMetric; label: string }[] = [
  { id: "overall", label: "Overall" },
  { id: "wind", label: "Wind" },
  { id: "rain", label: "Rain" },
  { id: "snow", label: "Snow" },
];

const TICKS = [0, 6, 12, 18, 24, 30, 36, 42, 48];

export function HeatmapControls({ startUtc, originOffsetSeconds }: HeatmapControlsProps) {
  const hour = useUiStore((s) => s.heatmapHour);
  const metric = useUiStore((s) => s.heatmapMetric);
  const isPlaying = useUiStore((s) => s.isPlaying);
  const setHeatmapHour = useUiStore((s) => s.setHeatmapHour);
  const setHeatmapMetric = useUiStore((s) => s.setHeatmapMetric);
  const setIsPlaying = useUiStore((s) => s.setIsPlaying);

  useEffect(() => {
    if (!isPlaying) return;
    const timer = window.setInterval(() => {
      const current = useUiStore.getState().heatmapHour;
      if (current >= 48) {
        useUiStore.getState().setHeatmapHour(0);
      } else {
        useUiStore.getState().setHeatmapHour(current + 1);
      }
    }, 400);
    return () => window.clearInterval(timer);
  }, [isPlaying]);

  const currentIso = new Date(Date.parse(startUtc) + hour * 3600 * 1000).toISOString();

  return (
    <div className="border-t border-slate-200 bg-white/95 px-4 py-3 backdrop-blur-sm">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:gap-4">
        <div className="flex items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={() => setIsPlaying(!isPlaying)}
            aria-label={isPlaying ? "Pause forecast animation" : "Play forecast animation"}
            className="flex h-9 w-9 items-center justify-center rounded-full bg-blue-600 text-white shadow-sm transition hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-400"
          >
            {isPlaying ? (
              <Pause className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Play className="h-4 w-4 translate-x-0.5" aria-hidden="true" />
            )}
          </button>
          <div className="min-w-[165px]">
            <div className="text-xs font-bold text-slate-900 tabular-nums">
              +{hour} hr forecast
            </div>
            <div className="text-[11px] text-slate-500">
              {formatLocalTime(currentIso, originOffsetSeconds)}
            </div>
          </div>
        </div>

        <div className="flex-1 min-w-0">
          <input
            type="range"
            min={0}
            max={48}
            step={1}
            value={hour}
            aria-label="Forecast hour offset from departure (0 to 48 hours)"
            onChange={(e) => {
              if (isPlaying) setIsPlaying(false);
              setHeatmapHour(Number(e.target.value));
            }}
            className="h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-blue-600"
          />
          <div className="mt-1 flex justify-between text-[10px] font-medium text-slate-400 tabular-nums">
            {TICKS.map((t) => (
              <span key={t}>+{t}h</span>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-1 shrink-0">
          {METRICS.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setHeatmapMetric(m.id)}
              className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition focus:outline-none focus:ring-2 focus:ring-blue-300 ${
                metric === m.id
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
