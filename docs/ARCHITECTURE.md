# Architecture

## Layering Rules

1. **`backend/apps/routing/domain/`** — Pure Python. Zero I/O, zero Django imports.
   - `types.py`: Dataclasses and `RiskLevel` `IntEnum`
   - `geometry.py`: Haversine, cumulative distances, rescaling, polyline interpolation, grid snapping, route overlap ratio
   - `risk.py`: Data-table thresholds (`wind`, `rain`, `snow`) and load-weight rules
   - `checkpoints.py`: Interval resolution, checkpoint sampling with last-gap rule, ETA-interpolated weather lookup
   - `metrics.py`: Stretch-ownership miles per risk level, mile-weighted average risk
   - `recommend.py`: Single-pass tournament ranking with tolerances, reason builder, `all_blocked` warning
   - `heatmap.py`: Deduplicated 0.1° corridor points (capped at 150) and compact 49-hour arrays
2. **`backend/apps/routing/providers/`** — Abstract interfaces (`RoutingProvider`, `GeocodingProvider`, `WeatherProvider`) with:
   - `mapbox.py`: Directions (`alternatives=true`, `polyline6`, `annotations=distance,duration`, via-waypoint fallback for <3 routes) + Geocoding autocomplete (24h cache)
   - `open_meteo.py`: Batched (50 coords/call), parallel (`ThreadPoolExecutor`), 0.1° grid-snapped forecast client with 30m cache and 1 retry on failure
   - `fakes.py`: Deterministic routes and moving storm cell for tests and local dev without API keys
3. **`backend/apps/routing/services/analyze.py`** — Orchestrates providers and domain logic into one JSON response (gzipped).
4. **`backend/apps/routing/api/`** — Thin DRF views, serializers, throttling, and consistent `{ "error": { "code", "message", "details" } }` envelopes.

## Heatmap Performance Design

- All 49 hours (`0..48h` after departure) are precomputed in the `/api/analyze` response as compact columnar arrays.
- On the client, `MapView` builds a single GeoJSON `FeatureCollection` once per analysis with properties `r0..r48`, `w0..w48`, `p0..p48`, `s0..s48`.
- When the user scrubs the slider or clicks Play, Zustand updates `heatmapHour`. A non-React `useUiStore.subscribe` listener throttled with `requestAnimationFrame` calls `map.setPaintProperty(...)` directly on the MapLibre GPU layers and updates the truck position marker. No React re-render of `MapView`, no `setData` on the heatmap source, and zero network requests.
