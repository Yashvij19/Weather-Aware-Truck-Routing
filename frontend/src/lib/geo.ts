import polyline from "@mapbox/polyline";
import type { Checkpoint, HeatmapPayload, RouteResult } from "../api/types";

export type LngLat = [number, number];

export function decodeRouteGeometry(encoded: string): LngLat[] {
  const latLngs = polyline.decode(encoded, 6) as [number, number][];
  return latLngs.map(([lat, lon]) => [lon, lat]);
}

function perpDistanceSq(p: LngLat, a: LngLat, b: LngLat): number {
  let x = a[0];
  let y = a[1];
  let dx = b[0] - x;
  let dy = b[1] - y;
  if (dx !== 0 || dy !== 0) {
    const t = ((p[0] - x) * dx + (p[1] - y) * dy) / (dx * dx + dy * dy);
    if (t > 1) {
      x = b[0];
      y = b[1];
    } else if (t > 0) {
      x += dx * t;
      y += dy * t;
    }
  }
  dx = p[0] - x;
  dy = p[1] - y;
  return dx * dx + dy * dy;
}

/** Lightweight Douglas-Peucker simplification for display rendering only. */
export function simplifyLine(points: LngLat[], toleranceDeg = 0.0005): LngLat[] {
  if (points.length <= 2) return points;
  const sqTol = toleranceDeg * toleranceDeg;
  const keep = new Uint8Array(points.length);
  keep[0] = 1;
  keep[points.length - 1] = 1;
  const stack: [number, number][] = [[0, points.length - 1]];

  while (stack.length > 0) {
    const [first, last] = stack.pop()!;
    let maxDist = 0;
    let index = first;
    for (let i = first + 1; i < last; i++) {
      const dist = perpDistanceSq(points[i], points[first], points[last]);
      if (dist > maxDist) {
        index = i;
        maxDist = dist;
      }
    }
    if (maxDist > sqTol) {
      keep[index] = 1;
      stack.push([first, index], [index, last]);
    }
  }

  const out: LngLat[] = [];
  for (let i = 0; i < points.length; i++) {
    if (keep[i]) out.push(points[i]);
  }
  return out;
}

export function buildHeatmapGeoJson(heatmap: HeatmapPayload): GeoJSON.FeatureCollection {
  const features: GeoJSON.Feature[] = heatmap.points.map((pt, i) => {
    const props: Record<string, number> = {};
    const riskRow = heatmap.risk[i] ?? [];
    const windRow = heatmap.wind[i] ?? [];
    const rainRow = heatmap.rain[i] ?? [];
    const snowRow = heatmap.snow[i] ?? [];
    for (let h = 0; h < heatmap.hours; h++) {
      props[`r${h}`] = riskRow[h] ?? -1;
      props[`w${h}`] = windRow[h] ?? 0;
      props[`p${h}`] = rainRow[h] ?? 0;
      props[`s${h}`] = snowRow[h] ?? 0;
    }
    return {
      type: "Feature",
      geometry: { type: "Point", coordinates: [pt.lon, pt.lat] },
      properties: props,
    };
  });
  return { type: "FeatureCollection", features };
}

export function buildRiskSegmentsGeoJson(
  route: RouteResult,
  decoded: LngLat[],
): GeoJSON.FeatureCollection {
  const cps = route.checkpoints;
  if (cps.length < 2 || decoded.length < 2) {
    return { type: "FeatureCollection", features: [] };
  }
  const features: GeoJSON.Feature[] = [];
  const totalPts = decoded.length - 1;
  const totalDist = route.metrics.distance_mi || 1;

  for (let i = 0; i < cps.length - 1; i++) {
    const c0 = cps[i];
    const c1 = cps[i + 1];
    const i0 = Math.max(0, Math.min(totalPts, Math.round((c0.distance_mi / totalDist) * totalPts)));
    const i1 = Math.max(i0 + 1, Math.min(totalPts + 1, Math.round((c1.distance_mi / totalDist) * totalPts) + 1));
    const slice = decoded.slice(i0, i1);
    if (slice.length < 2) continue;
    const level = c0.risk?.level ?? "unknown";
    features.push({
      type: "Feature",
      geometry: { type: "LineString", coordinates: slice },
      properties: { routeId: route.id, level },
    });
  }
  return { type: "FeatureCollection", features };
}

export function interpolateTruckPosition(checkpoints: Checkpoint[], hourOffset: number): LngLat | null {
  if (checkpoints.length === 0) return null;
  const startMs = Date.parse(checkpoints[0].eta_utc);
  const targetMs = startMs + hourOffset * 3600 * 1000;
  if (targetMs <= startMs) return [checkpoints[0].lon, checkpoints[0].lat];
  const last = checkpoints[checkpoints.length - 1];
  if (targetMs >= Date.parse(last.eta_utc)) return [last.lon, last.lat];

  for (let i = 0; i < checkpoints.length - 1; i++) {
    const a = checkpoints[i];
    const b = checkpoints[i + 1];
    const ta = Date.parse(a.eta_utc);
    const tb = Date.parse(b.eta_utc);
    if (targetMs >= ta && targetMs <= tb) {
      const span = tb - ta || 1;
      const w = (targetMs - ta) / span;
      return [a.lon + (b.lon - a.lon) * w, a.lat + (b.lat - a.lat) * w];
    }
  }
  return [last.lon, last.lat];
}
