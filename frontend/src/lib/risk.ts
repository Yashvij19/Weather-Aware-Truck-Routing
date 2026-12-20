import type { HeatmapMetric, RiskLevelKey } from "../api/types";

export const RISK_COLORS: Record<RiskLevelKey, string> = {
  low: "#2E9E5B",
  moderate: "#F2C230",
  high: "#F08A24",
  severe: "#D7263D",
  no_travel: "#5B1A6B",
  unknown: "#9AA0A6",
};

export const RISK_LABELS: Record<RiskLevelKey, string> = {
  low: "Low",
  moderate: "Moderate",
  high: "High",
  severe: "Severe",
  no_travel: "No Travel",
  unknown: "Unknown",
};

export const RISK_ORDER: Exclude<RiskLevelKey, "unknown">[] = [
  "low",
  "moderate",
  "high",
  "severe",
  "no_travel",
];

// Distinct neutral hues for route polylines so they never clash with risk colours.
export const ROUTE_COLORS: Record<string, string> = {
  "route-1": "#2563EB", // blue
  "route-2": "#0D9488", // teal
  "route-3": "#9333EA", // magenta/violet
};

export function getRouteColor(routeId: string): string {
  return ROUTE_COLORS[routeId] ?? "#334155";
}

export function getMetricPropertyName(metric: HeatmapMetric, hour: number): string {
  const h = Math.max(0, Math.min(48, Math.round(hour)));
  switch (metric) {
    case "wind":
      return `w${h}`;
    case "rain":
      return `p${h}`;
    case "snow":
      return `s${h}`;
    case "overall":
    default:
      return `r${h}`;
  }
}

/**
 * Build a MapLibre `heatmap-weight` expression for a given metric & hour.
 * Returns normalized 0..1 weight without triggering React re-renders or setData().
 */
export function buildHeatmapWeightExpression(
  metric: HeatmapMetric,
  hour: number,
): unknown[] {
  const prop = getMetricPropertyName(metric, hour);
  if (metric === "wind") {
    return ["interpolate", ["linear"], ["get", prop], 0, 0, 15, 0.1, 25, 0.3, 35, 0.55, 45, 0.8, 55, 1];
  }
  if (metric === "rain") {
    return ["interpolate", ["linear"], ["get", prop], 0, 0, 0.1, 0.25, 0.25, 0.5, 0.5, 0.8, 1.0, 1];
  }
  if (metric === "snow") {
    return ["interpolate", ["linear"], ["get", prop], 0, 0, 0.5, 0.25, 1.0, 0.5, 2.0, 0.8, 3.0, 1];
  }
  // overall risk level 0..4 (-1 = unknown -> 0)
  return ["interpolate", ["linear"], ["get", prop], -1, 0, 0, 0.05, 1, 0.25, 2, 0.52, 3, 0.8, 4, 1];
}

export function buildCircleColorExpression(metric: HeatmapMetric, hour: number): unknown[] {
  const prop = getMetricPropertyName(metric, hour);
  if (metric === "wind") {
    return [
      "step",
      ["get", prop],
      RISK_COLORS.low,
      25,
      RISK_COLORS.moderate,
      35,
      RISK_COLORS.high,
      45,
      RISK_COLORS.severe,
      55,
      RISK_COLORS.no_travel,
    ];
  }
  if (metric === "rain") {
    return [
      "step",
      ["get", prop],
      RISK_COLORS.low,
      0.1,
      RISK_COLORS.moderate,
      0.25,
      RISK_COLORS.high,
      0.5,
      RISK_COLORS.severe,
      1.01,
      RISK_COLORS.no_travel,
    ];
  }
  if (metric === "snow") {
    return [
      "step",
      ["get", prop],
      RISK_COLORS.low,
      0.5,
      RISK_COLORS.moderate,
      1.0,
      RISK_COLORS.high,
      2.0,
      RISK_COLORS.severe,
      3.01,
      RISK_COLORS.no_travel,
    ];
  }
  return [
    "match",
    ["get", prop],
    0,
    RISK_COLORS.low,
    1,
    RISK_COLORS.moderate,
    2,
    RISK_COLORS.high,
    3,
    RISK_COLORS.severe,
    4,
    RISK_COLORS.no_travel,
    RISK_COLORS.unknown,
  ];
}
