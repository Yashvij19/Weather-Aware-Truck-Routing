# Weather-Aware Truck Routing

A full-stack web application that compares **3 truck route options** between US cities using **ETA-synchronized hourly weather forecasts**, **truck load-weight risk rules**, and a **GPU-rendered 0–48 hour corridor heatmap**.

Built with a clean layered architecture: **Django 5 + Django REST Framework** backend with a pure, thoroughly tested Python domain engine, and a **React 18 + Vite + TypeScript + MapLibre GL JS** frontend.

---

## What Was Built

- **3-Route Corridor Analysis**: Fetches primary + up to 2 alternative routes (with automatic via-waypoint fallback when the routing provider returns fewer than 3).
- **Dynamic Checkpoints & True ETAs**: Places checkpoints every `10`, `25`, or `50` miles (with `Auto` default: <150 mi → 10, 150–600 mi → 25, >600 mi → 50). ETAs are interpolated from cumulative segment durations, not a flat average speed.
- **ETA-Synced Weather & Risk Engine**: Fetches hourly weather forecasts (wind, gusts, rain, showers, snowfall, temperature, weather code) for each checkpoint at its actual arrival time and classifies risk (`Low`, `Moderate`, `High`, `Severe`, `No Travel`) using a data-table threshold engine plus truck load rules:
  - `wind >= 55 mph` → **No Travel** (any load)
  - `45 <= wind < 55 mph` and `load > 30,000 lb` → **No Travel**
  - `35 <= wind < 45 mph` and `load > 40,000 lb` → raised to at least **Severe**
- **Smart Route Recommendation**: Ranks routes via pairwise tolerance tournament in strict priority order: `No Travel miles` → `Severe miles` → `High miles` → `Average risk` → `Duration` → `Distance`, generating a plain-English reason and handling `all_blocked` scenarios with a warning banner.
- **Interactive Map & Smooth 0–48h Heatmap**:
  - Displays all 3 routes simultaneously with selectable casing, risk-coloured segments, checkpoint markers, and rich popups showing ETA, weather values, and triggered load rules.
  - Native MapLibre GL GPU `heatmap` layer driven by `setPaintProperty` inside `requestAnimationFrame` — **zero network refetches and zero React map re-renders while scrubbing** the 0–48 hour forecast slider or playing the animation.
  - Includes a truck position marker that moves along the selected route as you scrub hours.
  - Polished loading states for initial map tiles, route analysis, and geocoding autocomplete.
- **Side-by-Side Comparison & Checkpoint Explorer**: Route cards with stacked `RiskBar`, comparison table highlighting the best value per row, and clickable checkpoint list that flies the map directly to any mile marker.

---

## Architecture

```text
React SPA (Vite + TS + MapLibre GL)
   │  HTTPS / JSON (gzipped)
   ▼
Django 5 + DRF API
   ├── api/        Thin views, DRF serializers, throttling, OpenAPI schema
   ├── services/   Orchestrates routing, sampling, weather batching & scoring
   ├── domain/     Pure Python logic (zero I/O, zero Django imports)
   │     ├── types.py        Dataclasses & RiskLevel enum
   │     ├── geometry.py     Haversine, cumulative dist, interpolation, snapping
   │     ├── risk.py         Threshold table & truck load-weight rules
   │     ├── checkpoints.py  Interval rules, sampling & ETA weather interpolation
   │     ├── metrics.py      Stretch-ownership miles & weighted average risk
   │     ├── recommend.py    Tolerance-based ranking & explanation builder
   │     └── heatmap.py      0.1° corridor points & 49-hour columnar arrays
   └── providers/  Swappable interfaces
         ├── mapbox.py       Directions (polyline6) + Geocoding (24h cache)
         ├── open_meteo.py   Batched parallel hourly weather (30m cache)
         └── fakes.py        Deterministic local/test provider (moving storm cell)
```

For deeper design details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/RISK_RULES.md](docs/RISK_RULES.md).

---

## Tech Stack

### Frontend
- **Build & Language**: Vite 6, React 18, TypeScript (strict mode)
- **Mapping & Heatmap**: MapLibre GL JS (GPU `heatmap`, `circle`, and `line` layers), `@mapbox/polyline`, OpenFreeMap tiles
- **State**: TanStack Query (server state), Zustand (UI state & imperative rAF slider updates)
- **Forms & Validation**: React Hook Form + Zod
- **Styling & Icons**: Tailwind CSS, Lucide React
- **Testing**: Vitest + React Testing Library

### Backend
- **Framework**: Django 5, Django REST Framework, `django-cors-headers`, `drf-spectacular`
- **HTTP & Geo**: `httpx` (parallel batched fetching via `ThreadPoolExecutor`), `polyline`
- **Caching & Persistence**: Redis (`django-redis`) in production with local-memory fallback in dev; PostgreSQL in production with SQLite fallback locally
- **Quality**: `pytest`, `pytest-django`, `pytest-cov`, `respx`, `ruff`, `mypy`

---

## How to Start the Project

### Option 1: Local Development

#### 1. Backend
```bash
cd backend
python -m venv .venv

# Windows (Git Bash / MINGW64):
source .venv/Scripts/activate
# Windows (PowerShell):
# .\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000
```
> By default in dev, when `MAPBOX_ACCESS_TOKEN` is not set, the backend automatically uses deterministic fake providers (including a moving storm cell) so you can run and test everything without API keys. To use live Mapbox + Open-Meteo APIs, set `FAKE_PROVIDERS=0` and `MAPBOX_ACCESS_TOKEN=<your_token>` in your environment.

#### 2. Frontend (in a second terminal)
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** and click **"Try: Chicago to Denver, 42,000 lb"** or search any US city.

### Option 2: Docker Compose
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000/api/health`

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Health check (`{"status": "ok"}`) |
| `GET` | `/api/geocode?q=...` | US place autocomplete |
| `POST` | `/api/analyze` | Analyze up to 3 routes, checkpoints, risk, recommendation, and 49-hour heatmap |
| `GET` | `/api/analyses/{id}` | Retrieve a persisted analysis by UUID |
| `GET` | `/api/schema/` | OpenAPI schema (`drf-spectacular`) |

---

## Testing & Linting

```bash
# Backend
cd backend
pytest --cov=apps/routing/domain --cov-report=term-missing
ruff check apps config
mypy apps config

# Frontend
cd frontend
npm run typecheck
npm test
npm run build
```

---

## Assumptions & Known Limitations

- **Checkpoint intervals**: `Auto` chooses `10`, `25`, or `50` mi based on total route distance. Origin and destination are always included.
- **Wind & rain definitions**: Sustained `wind_speed_10m` is used by default (`WIND_METRIC=gust` switches to gusts). Rain intensity is `rain + showers` (excluding snow water equivalent).
- **Truck durations**: Driving durations are not truck-specific; configurable via `TRUCK_DURATION_FACTOR` (default `1.0`).
- **Forecast resolution**: Hourly on a ~0.1° (~7 mile) grid; localized microclimates may be underestimated.
- **Decision support**: This tool is not a substitute for official DOT / 511 road condition reports.
