import { Layers, Loader2, RefreshCw } from "lucide-react";
import maplibregl from "maplibre-gl";
import { memo, useEffect, useMemo, useRef, useState } from "react";
import type { AnalyzeResponse, Checkpoint } from "../../api/types";
import { formatLocalTime, weatherCodeLabel } from "../../lib/format";
import {
  buildHeatmapGeoJson,
  buildRiskSegmentsGeoJson,
  decodeRouteGeometry,
  interpolateTruckPosition,
  simplifyLine,
} from "../../lib/geo";
import {
  RISK_COLORS,
  RISK_LABELS,
  RISK_ORDER,
  ROUTE_COLORS,
  buildCircleColorExpression,
  buildHeatmapWeightExpression,
} from "../../lib/risk";
import { useUiStore } from "../../state/store";

const MAP_STYLE =
  (import.meta.env.VITE_MAP_STYLE_URL as string | undefined) ||
  "https://tiles.openfreemap.org/styles/liberty";

interface MapViewProps {
  data: AnalyzeResponse | null;
  isAnalyzing?: boolean;
}

function buildPopupHtml(cp: Checkpoint, routeId: string): string {
  const level = cp.risk?.level ?? "unknown";
  const color = RISK_COLORS[level];
  const label = RISK_LABELS[level];
  const localEta = formatLocalTime(cp.eta_utc, cp.utc_offset_seconds);
  const w = cp.weather;

  const driversHtml =
    cp.risk && cp.risk.drivers.length > 0
      ? `<div style="margin-top:8px;padding-top:6px;border-top:1px solid #e2e8f0;">
          <div style="font-size:10px;font-weight:700;text-transform:uppercase;color:#64748b;margin-bottom:3px;">Risk Drivers</div>
          <ul style="margin:0;padding-left:14px;font-size:11px;color:#0f172a;line-height:1.4;">
            ${cp.risk.drivers.map((d) => `<li>${d}</li>`).join("")}
          </ul>
        </div>`
      : "";

  const weatherHtml = w
    ? `<div style="display:grid;grid-template-columns:1fr 1fr;gap:4px 12px;margin-top:8px;font-size:11px;color:#334155;">
        <div><strong>Wind:</strong> ${w.wind_mph.toFixed(1)} mph</div>
        <div><strong>Gusts:</strong> ${w.gust_mph.toFixed(1)} mph</div>
        <div><strong>Rain:</strong> ${w.rain_in_hr.toFixed(2)} in/hr</div>
        <div><strong>Snow:</strong> ${w.snow_in_hr.toFixed(2)} in/hr</div>
        <div><strong>Temp:</strong> ${w.temp_f !== null ? `${Math.round(w.temp_f)}°F` : "N/A"}</div>
        <div><strong>Sky:</strong> ${weatherCodeLabel(w.weather_code)}</div>
      </div>`
    : `<div style="margin-top:8px;font-size:11px;color:#64748b;">Forecast unavailable for this ETA.</div>`;

  return `
    <div style="min-width:225px;font-family:Inter,system-ui,sans-serif;">
      <div style="background:${color};color:${level === "moderate" ? "#1e293b" : "#ffffff"};padding:8px 12px;display:flex;align-items:center;justify-content:space-between;gap:8px;">
        <span style="font-weight:700;font-size:12px;">${routeId.replace("route-", "Route ")} · Mile ${cp.mile_marker}</span>
        <span style="font-size:11px;font-weight:700;opacity:0.95;">${label}</span>
      </div>
      <div style="padding:10px 12px;background:#ffffff;">
        <div style="font-size:11px;color:#475569;"><strong>ETA:</strong> ${localEta}</div>
        ${weatherHtml}
        ${driversHtml}
      </div>
    </div>
  `;
}

export const MapView = memo(function MapView({ data, isAnalyzing = false }: MapViewProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const popupRef = useRef<maplibregl.Popup | null>(null);
  const styleReadyRef = useRef(false);
  const [legendOpen, setLegendOpen] = useState(true);
  const [mapLoading, setMapLoading] = useState(true);
  const [mapError, setMapError] = useState<string | null>(null);

  const selectedRouteId = useUiStore((s) => s.selectedRouteId);
  const hoveredRouteId = useUiStore((s) => s.hoveredRouteId);
  const layers = useUiStore((s) => s.layers);
  const selectedCheckpoint = useUiStore((s) => s.selectedCheckpoint);
  const toggleLayer = useUiStore((s) => s.toggleLayer);

  const decodedRoutes = useMemo(() => {
    if (!data) return new Map<string, [number, number][]>();
    const map = new Map<string, [number, number][]>();
    for (const r of data.routes) {
      map.set(r.id, simplifyLine(decodeRouteGeometry(r.geometry), 0.0005));
    }
    return map;
  }, [data]);

  const dataRef = useRef<AnalyzeResponse | null>(data);
  dataRef.current = data;

  // Initialize MapLibre instance once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: MAP_STYLE,
      center: [-96.0, 39.5],
      zoom: 4,
      attributionControl: { compact: true },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-left");

    map.on("error", () => {
      if (!styleReadyRef.current) {
        setMapError("Could not load map tiles. Check your internet connection.");
        setMapLoading(false);
      }
    });

    map.on("load", () => {
      styleReadyRef.current = true;
      setMapLoading(false);
      setMapError(null);

      // Sources
      map.addSource("heatmap-src", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource("routes-src", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource("risk-segments-src", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource("checkpoints-src", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource("truck-src", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });

      // Faint discrete circle layer under heatmap
      map.addLayer({
        id: "heat-circles",
        type: "circle",
        source: "heatmap-src",
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 8, 6, 18, 10, 32],
          "circle-color": buildCircleColorExpression("overall", 0) as maplibregl.ExpressionSpecification,
          "circle-opacity": 0.28,
          "circle-blur": 0.4,
        },
      });

      // GPU native heatmap layer
      map.addLayer({
        id: "heat-layer",
        type: "heatmap",
        source: "heatmap-src",
        paint: {
          "heatmap-weight": buildHeatmapWeightExpression("overall", 0) as maplibregl.ExpressionSpecification,
          "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 3, 0.7, 6, 1.0, 10, 1.3],
          "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 3, 22, 5, 34, 8, 60, 11, 88],
          "heatmap-opacity": 0.65,
          "heatmap-color": [
            "interpolate",
            ["linear"],
            ["heatmap-density"],
            0,
            "rgba(0,0,0,0)",
            0.15,
            "rgba(46,158,91,0.55)",
            0.35,
            "rgba(242,194,48,0.75)",
            0.6,
            "rgba(240,138,36,0.85)",
            0.82,
            "rgba(215,38,61,0.9)",
            1,
            "rgba(91,26,107,0.95)",
          ],
        },
      });

      // Unselected route polylines
      map.addLayer({
        id: "routes-unselected",
        type: "line",
        source: "routes-src",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": [
            "match",
            ["get", "routeId"],
            "route-1",
            ROUTE_COLORS["route-1"],
            "route-2",
            ROUTE_COLORS["route-2"],
            "route-3",
            ROUTE_COLORS["route-3"],
            "#334155",
          ],
          "line-width": 4,
          "line-opacity": 0.45,
        },
      });

      // Selected route white casing
      map.addLayer({
        id: "route-selected-casing",
        type: "line",
        source: "routes-src",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#FFFFFF",
          "line-width": 10,
          "line-opacity": 0.9,
        },
      });

      // Selected route base line
      map.addLayer({
        id: "route-selected",
        type: "line",
        source: "routes-src",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": [
            "match",
            ["get", "routeId"],
            "route-1",
            ROUTE_COLORS["route-1"],
            "route-2",
            ROUTE_COLORS["route-2"],
            "route-3",
            ROUTE_COLORS["route-3"],
            "#1E293B",
          ],
          "line-width": 6,
          "line-opacity": 1,
        },
      });

      // Selected route risk-coloured segments
      map.addLayer({
        id: "route-risk-segments",
        type: "line",
        source: "risk-segments-src",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": [
            "match",
            ["get", "level"],
            "low",
            RISK_COLORS.low,
            "moderate",
            RISK_COLORS.moderate,
            "high",
            RISK_COLORS.high,
            "severe",
            RISK_COLORS.severe,
            "no_travel",
            RISK_COLORS.no_travel,
            RISK_COLORS.unknown,
          ],
          "line-width": 6,
          "line-opacity": 0.95,
        },
      });

      // Checkpoints circle layer
      map.addLayer({
        id: "checkpoints-layer",
        type: "circle",
        source: "checkpoints-src",
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 4.5, 6, 6, 10, 7.5],
          "circle-color": [
            "match",
            ["get", "level"],
            "low",
            RISK_COLORS.low,
            "moderate",
            RISK_COLORS.moderate,
            "high",
            RISK_COLORS.high,
            "severe",
            RISK_COLORS.severe,
            "no_travel",
            RISK_COLORS.no_travel,
            RISK_COLORS.unknown,
          ],
          "circle-stroke-width": 1.8,
          "circle-stroke-color": "#FFFFFF",
        },
      });

      // Truck position marker at slider hour h
      map.addLayer({
        id: "truck-marker",
        type: "circle",
        source: "truck-src",
        paint: {
          "circle-radius": 9,
          "circle-color": "#0F172A",
          "circle-stroke-width": 3,
          "circle-stroke-color": "#FFFFFF",
        },
      });

      // Click handlers
      map.on("click", "checkpoints-layer", (e) => {
        const feat = e.features?.[0];
        if (!feat || !dataRef.current) return;
        const routeId = String(feat.properties?.routeId ?? "");
        const idx = Number(feat.properties?.index ?? -1);
        const route = dataRef.current.routes.find((r) => r.id === routeId);
        const cp = route?.checkpoints.find((c) => c.index === idx);
        if (!cp) return;

        popupRef.current?.remove();
        popupRef.current = new maplibregl.Popup({ offset: 12, maxWidth: "280px" })
          .setLngLat([cp.lon, cp.lat])
          .setHTML(buildPopupHtml(cp, routeId))
          .addTo(map);
        useUiStore.getState().setSelectedCheckpoint({ routeId, index: idx });
      });

      map.on("click", "routes-unselected", (e) => {
        const feat = e.features?.[0];
        const routeId = feat?.properties?.routeId;
        if (routeId) {
          useUiStore.getState().setSelectedRouteId(String(routeId));
        }
      });

      map.on("mouseenter", "checkpoints-layer", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "checkpoints-layer", () => {
        map.getCanvas().style.cursor = "";
      });
      map.on("mouseenter", "routes-unselected", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "routes-unselected", () => {
        map.getCanvas().style.cursor = "";
      });
    });

    mapRef.current = map;
    return () => {
      popupRef.current?.remove();
      map.remove();
      mapRef.current = null;
      styleReadyRef.current = false;
    };
  }, []);

  // Load new analysis data into GeoJSON sources once per analysis
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReadyRef.current || !data) return;

    const heatSrc = map.getSource("heatmap-src") as maplibregl.GeoJSONSource | undefined;
    heatSrc?.setData(buildHeatmapGeoJson(data.heatmap));

    const routeFeatures: GeoJSON.Feature[] = data.routes.map((r) => ({
      type: "Feature",
      geometry: { type: "LineString", coordinates: decodedRoutes.get(r.id) ?? [] },
      properties: { routeId: r.id },
    }));
    const routeSrc = map.getSource("routes-src") as maplibregl.GeoJSONSource | undefined;
    routeSrc?.setData({ type: "FeatureCollection", features: routeFeatures });

    // Fit bounds to all routes
    const bounds = new maplibregl.LngLatBounds();
    for (const r of data.routes) {
      for (const coord of decodedRoutes.get(r.id) ?? []) {
        bounds.extend(coord);
      }
    }
    if (!bounds.isEmpty()) {
      map.fitBounds(bounds, { padding: 60, duration: 700, maxZoom: 11 });
    }
  }, [data, decodedRoutes]);

  // Update selected/hovered route layers & checkpoints
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReadyRef.current) return;

    const activeId = selectedRouteId ?? data?.recommendation.recommended_route_id ?? "";
    const highlightId = hoveredRouteId ?? activeId;

    map.setFilter("route-selected-casing", ["==", ["get", "routeId"], activeId]);
    map.setFilter("route-selected", ["==", ["get", "routeId"], activeId]);
    map.setFilter("routes-unselected", ["!=", ["get", "routeId"], activeId]);
    map.setPaintProperty("routes-unselected", "line-opacity", [
      "case",
      ["==", ["get", "routeId"], highlightId],
      0.85,
      0.42,
    ]);

    const activeRoute = data?.routes.find((r) => r.id === activeId);
    const cpSrc = map.getSource("checkpoints-src") as maplibregl.GeoJSONSource | undefined;
    const riskSegSrc = map.getSource("risk-segments-src") as maplibregl.GeoJSONSource | undefined;

    if (activeRoute) {
      const cpFeatures: GeoJSON.Feature[] = activeRoute.checkpoints.map((cp) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [cp.lon, cp.lat] },
        properties: {
          routeId: activeRoute.id,
          index: cp.index,
          level: cp.risk?.level ?? "unknown",
        },
      }));
      cpSrc?.setData({ type: "FeatureCollection", features: cpFeatures });
      riskSegSrc?.setData(
        buildRiskSegmentsGeoJson(activeRoute, decodedRoutes.get(activeRoute.id) ?? []),
      );
    } else {
      cpSrc?.setData({ type: "FeatureCollection", features: [] });
      riskSegSrc?.setData({ type: "FeatureCollection", features: [] });
    }
  }, [data, decodedRoutes, selectedRouteId, hoveredRouteId]);

  // Update layer visibility toggles
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReadyRef.current) return;
    map.setLayoutProperty("heat-layer", "visibility", layers.heatmap ? "visible" : "none");
    map.setLayoutProperty("heat-circles", "visibility", layers.heatmap ? "visible" : "none");
    map.setLayoutProperty(
      "checkpoints-layer",
      "visibility",
      layers.checkpoints ? "visible" : "none",
    );
    map.setLayoutProperty(
      "route-risk-segments",
      "visibility",
      layers.routeRiskColouring ? "visible" : "none",
    );
  }, [layers]);

  // Fly to checkpoint when clicked from the left list
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReadyRef.current || !selectedCheckpoint || !data) return;
    const route = data.routes.find((r) => r.id === selectedCheckpoint.routeId);
    const cp = route?.checkpoints.find((c) => c.index === selectedCheckpoint.index);
    if (!cp) return;
    map.flyTo({ center: [cp.lon, cp.lat], zoom: Math.max(map.getZoom(), 7), duration: 500 });
    popupRef.current?.remove();
    popupRef.current = new maplibregl.Popup({ offset: 12, maxWidth: "280px" })
      .setLngLat([cp.lon, cp.lat])
      .setHTML(buildPopupHtml(cp, selectedCheckpoint.routeId))
      .addTo(map);
  }, [selectedCheckpoint, data]);

  // Subscribe to heatmapHour & heatmapMetric imperatively inside rAF (ZERO React re-renders!)
  useEffect(() => {
    let rafId = 0;
    const apply = () => {
      rafId = 0;
      const map = mapRef.current;
      if (!map || !styleReadyRef.current) return;
      const state = useUiStore.getState();
      map.setPaintProperty(
        "heat-layer",
        "heatmap-weight",
        buildHeatmapWeightExpression(state.heatmapMetric, state.heatmapHour) as maplibregl.ExpressionSpecification,
      );
      map.setPaintProperty(
        "heat-circles",
        "circle-color",
        buildCircleColorExpression(state.heatmapMetric, state.heatmapHour) as maplibregl.ExpressionSpecification,
      );

      // Update truck position marker along selected route
      const currentData = dataRef.current;
      const activeId =
        state.selectedRouteId ?? currentData?.recommendation.recommended_route_id ?? "";
      const route = currentData?.routes.find((r) => r.id === activeId);
      const truckSrc = map.getSource("truck-src") as maplibregl.GeoJSONSource | undefined;
      if (route && truckSrc) {
        const pos = interpolateTruckPosition(route.checkpoints, state.heatmapHour);
        truckSrc.setData({
          type: "FeatureCollection",
          features: pos
            ? [{ type: "Feature", geometry: { type: "Point", coordinates: pos }, properties: {} }]
            : [],
        });
      }
    };

    const unsub = useUiStore.subscribe((state, prev) => {
      if (
        state.heatmapHour !== prev.heatmapHour ||
        state.heatmapMetric !== prev.heatmapMetric ||
        state.selectedRouteId !== prev.selectedRouteId
      ) {
        if (!rafId) rafId = window.requestAnimationFrame(apply);
      }
    });
    return () => {
      unsub();
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, []);

  return (
    <div className="relative h-full w-full bg-slate-200">
      <div ref={containerRef} className="h-full w-full" />

      {/* Initial map tile / style loader */}
      {mapLoading && (
        <div
          role="status"
          aria-live="polite"
          className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-slate-100/95 backdrop-blur-sm transition-opacity"
        >
          <div className="flex flex-col items-center gap-3 rounded-2xl border border-slate-200 bg-white px-6 py-5 shadow-md">
            <Loader2 className="h-7 w-7 animate-spin text-blue-600" aria-hidden="true" />
            <div className="text-center">
              <p className="text-sm font-semibold text-slate-900">Loading interactive map...</p>
              <p className="mt-0.5 text-xs text-slate-500">Fetching base map tiles and layers</p>
            </div>
          </div>
        </div>
      )}

      {/* Map load error fallback */}
      {mapError && !mapLoading && (
        <div
          role="alert"
          className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-slate-100/95 p-4"
        >
          <div className="flex max-w-xs flex-col items-center gap-2.5 rounded-2xl border border-red-200 bg-white px-6 py-5 text-center shadow-md">
            <p className="text-sm font-semibold text-slate-900">Map failed to load</p>
            <p className="text-xs text-slate-600">{mapError}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-1 inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Reload map
            </button>
          </div>
        </div>
      )}

      {/* Subtle overlay pill while analyzing routes/weather */}
      {isAnalyzing && !mapLoading && (
        <div
          role="status"
          aria-live="polite"
          className="pointer-events-none absolute left-1/2 top-4 z-20 -translate-x-1/2"
        >
          <div className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-white/95 px-4 py-2 text-xs font-semibold text-blue-800 shadow-lg backdrop-blur-sm">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-600" aria-hidden="true" />
            Fetching routes & weather forecast...
          </div>
        </div>
      )}

      {/* Layer toggles + legend (top-right) */}
      <div className="absolute right-3 top-3 z-10 w-48 rounded-xl border border-slate-200 bg-white/95 shadow-md backdrop-blur-sm">
        <button
          type="button"
          onClick={() => setLegendOpen((v) => !v)}
          className="flex w-full items-center justify-between px-3 py-2 text-xs font-bold text-slate-800"
        >
          <span className="inline-flex items-center gap-1.5">
            <Layers className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
            Layers & Legend
          </span>
          <span className="text-[10px] text-slate-500">{legendOpen ? "Hide" : "Show"}</span>
        </button>

        {legendOpen && (
          <div className="space-y-2.5 border-t border-slate-100 px-3 py-2.5 text-[11px]">
            <div className="space-y-1.5">
              <label className="flex items-center gap-2 cursor-pointer text-slate-700">
                <input
                  type="checkbox"
                  checked={layers.heatmap}
                  onChange={() => toggleLayer("heatmap")}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-400"
                />
                Weather heatmap
              </label>
              <label className="flex items-center gap-2 cursor-pointer text-slate-700">
                <input
                  type="checkbox"
                  checked={layers.checkpoints}
                  onChange={() => toggleLayer("checkpoints")}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-400"
                />
                Checkpoints
              </label>
              <label className="flex items-center gap-2 cursor-pointer text-slate-700">
                <input
                  type="checkbox"
                  checked={layers.routeRiskColouring}
                  onChange={() => toggleLayer("routeRiskColouring")}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-400"
                />
                Risk-coloured route
              </label>
            </div>

            <div className="border-t border-slate-100 pt-2">
              <div className="mb-1 text-[10px] font-bold uppercase tracking-wide text-slate-500">
                Risk Levels
              </div>
              <div className="grid grid-cols-2 gap-1">
                {RISK_ORDER.map((lvl) => (
                  <div key={lvl} className="flex items-center gap-1.5 text-slate-700">
                    <span
                      className={`inline-block h-2.5 w-2.5 shrink-0 rounded-full ${
                        lvl === "no_travel" ? "badge-no-travel" : ""
                      }`}
                      style={{ backgroundColor: lvl === "no_travel" ? undefined : RISK_COLORS[lvl] }}
                      aria-hidden="true"
                    />
                    <span className="truncate">{RISK_LABELS[lvl]}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
});
