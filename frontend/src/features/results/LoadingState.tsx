import { useEffect, useState } from "react";

const STEPS = [
  "Finding up to 3 route corridors",
  "Sampling checkpoints & calculating ETAs",
  "Fetching hourly weather forecasts",
  "Scoring risk & building heatmap",
];

export function LoadingState() {
  const [stepIndex, setStepIndex] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setStepIndex((i) => (i < STEPS.length - 1 ? i + 1 : i));
    }, 900);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
      <div className="space-y-1">
        <div className="text-xs font-semibold text-blue-700">{STEPS[stepIndex]}...</div>
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
          <div
            className="h-full rounded-full bg-blue-600 transition-all duration-500"
            style={{ width: `${((stepIndex + 1) / STEPS.length) * 100}%` }}
          />
        </div>
      </div>

      <div className="space-y-2.5 animate-pulse">
        {[0, 1, 2].map((i) => (
          <div key={i} className="rounded-lg border border-slate-100 p-3 space-y-2">
            <div className="flex justify-between">
              <div className="h-3.5 w-24 rounded bg-slate-200" />
              <div className="h-3.5 w-14 rounded bg-slate-200" />
            </div>
            <div className="h-2.5 w-full rounded bg-slate-200" />
            <div className="h-3 w-2/3 rounded bg-slate-100" />
          </div>
        ))}
      </div>
    </div>
  );
}
