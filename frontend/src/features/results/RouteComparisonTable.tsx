import type { RouteResult } from "../../api/types";
import { formatDuration } from "../../lib/format";

interface RouteComparisonTableProps {
  routes: RouteResult[];
  selectedRouteId: string | null;
  onSelectRoute: (id: string) => void;
}

export function RouteComparisonTable({
  routes,
  selectedRouteId,
  onSelectRoute,
}: RouteComparisonTableProps) {
  if (routes.length === 0) return null;

  const rows: {
    label: string;
    values: number[];
    format: (v: number) => string;
  }[] = [
    {
      label: "Duration",
      values: routes.map((r) => r.metrics.duration_s),
      format: formatDuration,
    },
    {
      label: "Distance",
      values: routes.map((r) => r.metrics.distance_mi),
      format: (v) => `${v.toFixed(0)} mi`,
    },
    {
      label: "No Travel",
      values: routes.map((r) => r.metrics.miles_by_level.no_travel),
      format: (v) => `${v.toFixed(0)} mi`,
    },
    {
      label: "Severe",
      values: routes.map((r) => r.metrics.miles_by_level.severe),
      format: (v) => `${v.toFixed(0)} mi`,
    },
    {
      label: "High",
      values: routes.map((r) => r.metrics.miles_by_level.high),
      format: (v) => `${v.toFixed(0)} mi`,
    },
    {
      label: "Avg risk",
      values: routes.map((r) => r.metrics.avg_risk),
      format: (v) => v.toFixed(2),
    },
  ];

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-left text-[11px]">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50">
            <th className="px-2.5 py-2 font-semibold text-slate-600">Metric</th>
            {routes.map((r) => (
              <th
                key={r.id}
                onClick={() => onSelectRoute(r.id)}
                className={`cursor-pointer px-2 py-2 text-right font-semibold ${
                  r.id === selectedRouteId ? "text-blue-700" : "text-slate-700"
                }`}
              >
                {r.id.replace("route-", "R")}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((row) => {
            const bestVal = Math.min(...row.values);
            return (
              <tr key={row.label}>
                <td className="px-2.5 py-1.5 font-medium text-slate-600">{row.label}</td>
                {row.values.map((val, idx) => {
                  const isBest = val === bestVal;
                  return (
                    <td
                      key={`${row.label}-${routes[idx].id}`}
                      className={`px-2 py-1.5 text-right tabular-nums ${
                        isBest ? "font-bold text-emerald-700" : "text-slate-700"
                      }`}
                    >
                      {row.format(val)}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
