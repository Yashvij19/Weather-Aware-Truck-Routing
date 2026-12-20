import { Sparkles, Truck } from "lucide-react";
import { useState } from "react";
import { useAnalyze } from "./api/hooks";
import type { AnalyzeRequest, AnalyzeResponse, LocationInput } from "./api/types";
import { HeatmapControls } from "./features/heatmap/HeatmapControls";
import { MapView } from "./features/map/MapView";
import { CheckpointList } from "./features/results/CheckpointList";
import { ErrorState } from "./features/results/ErrorState";
import { LoadingState } from "./features/results/LoadingState";
import { RecommendationBanner } from "./features/results/RecommendationBanner";
import { RouteCard } from "./features/results/RouteCard";
import { RouteComparisonTable } from "./features/results/RouteComparisonTable";
import { TripForm } from "./features/trip-form/TripForm";
import { defaultNextFullHour } from "./lib/format";
import { useUiStore } from "./state/store";

const EXAMPLE_TRIP = {
  origin: {
    label: "Chicago, Illinois, United States",
    lat: 41.8781,
    lon: -87.6298,
  } satisfies LocationInput,
  destination: {
    label: "Denver, Colorado, United States",
    lat: 39.7392,
    lon: -104.9903,
  } satisfies LocationInput,
  loadWeightLb: 42_000,
};

export function App() {
  const [lastRequest, setLastRequest] = useState<AnalyzeRequest | null>(null);
  const [exampleSeed, setExampleSeed] = useState<typeof EXAMPLE_TRIP | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);

  const selectedRouteId = useUiStore((s) => s.selectedRouteId);
  const selectedCheckpoint = useUiStore((s) => s.selectedCheckpoint);
  const setSelectedRouteId = useUiStore((s) => s.setSelectedRouteId);
  const setHoveredRouteId = useUiStore((s) => s.setHoveredRouteId);
  const setSelectedCheckpoint = useUiStore((s) => s.setSelectedCheckpoint);
  const resetForNewAnalysis = useUiStore((s) => s.resetForNewAnalysis);

  const analyze = useAnalyze((data) => {
    setResult(data);
    resetForNewAnalysis(data.recommendation.recommended_route_id);
  });

  function handleAnalyze(req: AnalyzeRequest) {
    setLastRequest(req);
    analyze.mutate(req);
  }

  function handleTryExample() {
    setExampleSeed({ ...EXAMPLE_TRIP });
    handleAnalyze({
      origin: EXAMPLE_TRIP.origin,
      destination: EXAMPLE_TRIP.destination,
      departure_time: defaultNextFullHour().toISOString(),
      load_weight_lb: EXAMPLE_TRIP.loadWeightLb,
      checkpoint_interval_mi: "auto",
    });
  }

  const activeRoute =
    result?.routes.find((r) => r.id === selectedRouteId) ??
    result?.routes.find((r) => r.id === result.recommendation.recommended_route_id) ??
    result?.routes[0] ??
    null;

  const originOffset = activeRoute?.checkpoints[0]?.utc_offset_seconds ?? 0;

  return (
    <div className="flex h-screen flex-col bg-slate-50">
      {/* Header */}
      <header className="flex h-13 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4 py-2.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white shadow-sm">
            <Truck className="h-4.5 w-4.5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-sm font-bold leading-tight text-slate-900">
              Weather-Aware Truck Routing
            </h1>
            <p className="text-[11px] text-slate-500">
              ETA-synced weather risk & load-rule route advisor
            </p>
          </div>
        </div>
        {result && (
          <div className="hidden sm:flex items-center gap-3 text-[11px] text-slate-500">
            <span>
              Checkpoints every <strong>{result.meta.interval_mi} mi</strong>
            </span>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium text-slate-600">
              {result.meta.weather_source}
            </span>
          </div>
        )}
      </header>

      {/* Main split layout */}
      <div className="flex flex-1 flex-col overflow-hidden md:flex-row">
        {/* Left sidebar */}
        <aside className="flex w-full shrink-0 flex-col border-b border-slate-200 bg-white md:w-[400px] md:border-b-0 md:border-r md:overflow-y-auto max-h-[50vh] md:max-h-none overflow-y-auto">
          <div className="border-b border-slate-100 p-4">
            <TripForm
              isLoading={analyze.isPending}
              onSubmit={handleAnalyze}
              externalExample={exampleSeed}
            />
          </div>

          <div className="flex-1 space-y-4 p-4">
            {analyze.isPending && <LoadingState />}

            {analyze.isError && (
              <ErrorState
                error={analyze.error}
                onRetry={() => {
                  if (lastRequest) handleAnalyze(lastRequest);
                }}
              />
            )}

            {!analyze.isPending && !analyze.isError && !result && (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-center">
                <p className="text-xs font-semibold text-slate-800">
                  Compare 3 routes by ETA weather risk
                </p>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                  Enter an origin, destination, departure time, and load weight to see risk
                  levels along every checkpoint and scrub a 48-hour forecast heatmap.
                </p>
                <button
                  type="button"
                  onClick={handleTryExample}
                  className="mt-3 inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-100"
                >
                  <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  Try: Chicago to Denver, 42,000 lb
                </button>
              </div>
            )}

            {result && !analyze.isPending && (
              <>
                <RecommendationBanner
                  recommendation={result.recommendation}
                  notices={result.meta.notices}
                />

                <section aria-label="Route options" className="space-y-2">
                  <h2 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    Route Options ({result.routes.length})
                  </h2>
                  <div className="space-y-2">
                    {result.routes.map((r) => (
                      <RouteCard
                        key={r.id}
                        route={r}
                        isSelected={activeRoute?.id === r.id}
                        onSelect={() => setSelectedRouteId(r.id)}
                        onHover={(hovering) => setHoveredRouteId(hovering ? r.id : null)}
                      />
                    ))}
                  </div>
                </section>

                <section aria-label="Route comparison" className="space-y-2">
                  <h2 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    Side-by-Side Comparison
                  </h2>
                  <RouteComparisonTable
                    routes={result.routes}
                    selectedRouteId={activeRoute?.id ?? null}
                    onSelectRoute={setSelectedRouteId}
                  />
                </section>

                {activeRoute && (
                  <section aria-label="Route checkpoints" className="space-y-2">
                    <h2 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                      Checkpoints — {activeRoute.id.replace("route-", "Route ")} (
                      {activeRoute.checkpoints.length})
                    </h2>
                    <CheckpointList
                      checkpoints={activeRoute.checkpoints}
                      selectedIndex={
                        selectedCheckpoint?.routeId === activeRoute.id
                          ? selectedCheckpoint.index
                          : null
                      }
                      onSelect={(idx) =>
                        setSelectedCheckpoint({ routeId: activeRoute.id, index: idx })
                      }
                    />
                  </section>
                )}
              </>
            )}
          </div>
        </aside>

        {/* Map + Heatmap bar */}
        <main className="relative flex flex-1 flex-col overflow-hidden">
          <div className="flex-1 relative">
            <MapView data={result} isAnalyzing={analyze.isPending} />
          </div>
          {result && (
            <HeatmapControls
              startUtc={result.heatmap.start_utc}
              originOffsetSeconds={originOffset}
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
