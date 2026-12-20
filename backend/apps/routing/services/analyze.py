from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import polyline
from django.conf import settings

from apps.routing.domain.checkpoints import resolve_interval, sample_at, sample_checkpoints
from apps.routing.domain.geometry import snap_coord
from apps.routing.domain.heatmap import HEATMAP_HOURS, build_heatmap_data, select_corridor_points
from apps.routing.domain.metrics import compute_route_metrics
from apps.routing.domain.recommend import recommend_routes
from apps.routing.domain.risk import assess
from apps.routing.domain.types import Checkpoint, Coord, ScoredRoute
from apps.routing.providers.base import GeocodingProvider, RoutingProvider, WeatherProvider
from apps.routing.providers.fakes import (
    FakeGeocodingProvider,
    FakeRoutingProvider,
    FakeWeatherProvider,
)
from apps.routing.providers.mapbox import MapboxGeocodingProvider, MapboxRoutingProvider
from apps.routing.providers.open_meteo import OpenMeteoWeatherProvider


def get_providers() -> tuple[RoutingProvider, GeocodingProvider, WeatherProvider, str]:
    """Instantiate providers based on FAKE_PROVIDERS setting."""
    if getattr(settings, "FAKE_PROVIDERS", False):
        return (
            FakeRoutingProvider(),
            FakeGeocodingProvider(),
            FakeWeatherProvider(),
            "fake-deterministic",
        )
    token = getattr(settings, "MAPBOX_ACCESS_TOKEN", "")
    ttl = int(getattr(settings, "WEATHER_CACHE_TTL_S", 1800))
    return (
        MapboxRoutingProvider(access_token=token),
        MapboxGeocodingProvider(access_token=token),
        OpenMeteoWeatherProvider(cache_ttl_s=ttl),
        "open-meteo",
    )


def _serialize_checkpoint(cp: Checkpoint) -> dict[str, Any]:
    weather_payload: dict[str, Any] | None = None
    risk_payload: dict[str, Any] | None = None
    if cp.weather is not None:
        weather_payload = {
            "wind_mph": cp.weather.wind_mph,
            "gust_mph": cp.weather.gust_mph,
            "rain_in_hr": cp.weather.rain_in_hr,
            "snow_in_hr": cp.weather.snow_in_hr,
            "temp_f": cp.weather.temp_f,
            "weather_code": cp.weather.weather_code,
        }
    if cp.assessment is not None:
        risk_payload = {
            "level": cp.assessment.level.label,
            "wind": cp.assessment.wind_level.label,
            "rain": cp.assessment.rain_level.label,
            "snow": cp.assessment.snow_level.label,
            "drivers": cp.assessment.drivers,
        }
    return {
        "index": cp.index,
        "lat": round(cp.lat, 5),
        "lon": round(cp.lon, 5),
        "distance_mi": cp.distance_mi,
        "mile_marker": cp.mile_marker,
        "eta_utc": cp.eta_utc.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        "utc_offset_seconds": cp.utc_offset_seconds,
        "weather": weather_payload,
        "risk": risk_payload,
    }


def analyze_trip(
    payload: dict[str, Any],
    routing_provider: RoutingProvider | None = None,
    weather_provider: WeatherProvider | None = None,
    weather_source: str | None = None,
) -> dict[str, Any]:
    """Orchestrate routing, checkpoint sampling, weather fetch, risk scoring, and heatmap."""
    if routing_provider is None or weather_provider is None:
        rp, _, wp, src = get_providers()
        routing_provider = routing_provider or rp
        weather_provider = weather_provider or wp
        weather_source = weather_source or src
    else:
        weather_source = weather_source or "custom"

    origin_in = payload["origin"]
    dest_in = payload["destination"]
    origin = Coord(lat=float(origin_in["lat"]), lon=float(origin_in["lon"]))
    destination = Coord(lat=float(dest_in["lat"]), lon=float(dest_in["lon"]))
    depart_dt: datetime = payload["departure_time"]
    depart_utc = depart_dt.astimezone(UTC)
    load_lb = int(payload["load_weight_lb"])
    requested_interval = payload.get("checkpoint_interval_mi", "auto")

    truck_factor = float(getattr(settings, "TRUCK_DURATION_FACTOR", 1.0))
    wind_metric = str(getattr(settings, "WIND_METRIC", "sustained"))
    heatmap_spacing = float(getattr(settings, "HEATMAP_SPACING_MI", 20.0))

    routes = routing_provider.get_routes(origin, destination, depart_utc)
    if not routes:
        return {}

    primary_distance = routes[0].distance_mi
    interval_mi = resolve_interval(primary_distance, requested_interval)

    route_checkpoints: dict[str, list[Checkpoint]] = {}
    all_coords: list[Coord] = []
    latest_eta = depart_utc + timedelta(hours=HEATMAP_HOURS - 1)

    for route in routes:
        cps = sample_checkpoints(
            route=route,
            interval_mi=interval_mi,
            depart_at_utc=depart_utc,
            truck_duration_factor=truck_factor,
        )
        route_checkpoints[route.id] = cps
        for cp in cps:
            all_coords.append(snap_coord(cp.lat, cp.lon))
            if cp.eta_utc > latest_eta:
                latest_eta = cp.eta_utc

    corridor_points = select_corridor_points(routes, spacing_mi=heatmap_spacing)
    all_coords.extend(corridor_points)
    unique_coords = list(dict.fromkeys(all_coords))

    heatmap_start = depart_utc.replace(minute=0, second=0, microsecond=0)
    weather_by_coord = weather_provider.get_hourly(
        points=unique_coords,
        start=heatmap_start,
        end=latest_eta,
    )

    scored_routes: list[ScoredRoute] = []
    has_unknown_forecast = False
    for route in routes:
        cps = route_checkpoints[route.id]
        for cp in cps:
            key = snap_coord(cp.lat, cp.lon)
            series = weather_provider_lookup(weather_by_coord, key)
            if series is not None:
                cp.utc_offset_seconds = series.utc_offset_seconds
            sample = sample_at(series, cp.eta_utc)
            if sample is not None:
                cp.weather = sample
                cp.assessment = assess(sample, load_lb=load_lb, wind_metric=wind_metric)
            else:
                has_unknown_forecast = True

        metrics = compute_route_metrics(
            route=route,
            checkpoints=cps,
            depart_at_utc=depart_utc,
            truck_duration_factor=truck_factor,
        )
        scored_routes.append(ScoredRoute(route=route, checkpoints=cps, metrics=metrics))

    recommendation = recommend_routes(scored_routes)
    heatmap = build_heatmap_data(
        corridor_points=corridor_points,
        weather_by_coord=weather_by_coord,
        start_utc=heatmap_start,
        load_lb=load_lb,
        wind_metric=wind_metric,
        hours=HEATMAP_HOURS,
    )

    notices: list[str] = []
    if len(routes) < 3:
        notices.append(
            f"Only {len(routes)} distinct route{'s' if len(routes) != 1 else ''} "
            "available for this origin and destination."
        )
    if has_unknown_forecast:
        notices.append(
            "Some checkpoint ETAs fall outside the available forecast window "
            "and are marked unknown."
        )
    if (latest_eta - depart_utc).total_seconds() > 48 * 3600:
        notices.append("Forecast uncertainty increases beyond 48 hours from now.")

    routes_out: list[dict[str, Any]] = []
    for sr in scored_routes:
        geom_tuples = [(p.lat, p.lon) for p in sr.route.geometry]
        encoded_geom = polyline.encode(geom_tuples, precision=6)
        routes_out.append(
            {
                "id": sr.route.id,
                "label": sr.labels[0] if sr.labels else sr.route.summary,
                "labels": sr.labels,
                "summary": sr.route.summary,
                "geometry": encoded_geom,
                "metrics": {
                    "distance_mi": sr.metrics.distance_mi,
                    "duration_s": sr.metrics.duration_s,
                    "departure_utc": sr.metrics.departure_utc.astimezone(UTC)
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "arrival_utc": sr.metrics.arrival_utc.astimezone(UTC)
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "miles_by_level": {
                        lvl.label: val for lvl, val in sr.metrics.miles_by_level.items()
                    },
                    "unknown_miles": sr.metrics.unknown_miles,
                    "avg_risk": sr.metrics.avg_risk,
                    "max_level": (
                        sr.metrics.max_level.label
                        if sr.metrics.max_level is not None
                        else "unknown"
                    ),
                    "worst_checkpoint_index": sr.metrics.worst_checkpoint_index,
                },
                "checkpoints": [_serialize_checkpoint(cp) for cp in sr.checkpoints],
            }
        )

    return {
        "analysis_id": str(uuid4()),
        "input": {
            "origin": origin_in,
            "destination": dest_in,
            "departure_time": depart_dt.isoformat(),
            "load_weight_lb": load_lb,
            "checkpoint_interval_mi": requested_interval,
        },
        "meta": {
            "interval_mi": interval_mi,
            "routes_returned": len(routes_out),
            "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "weather_source": weather_source,
            "wind_metric": wind_metric,
            "truck_duration_factor": truck_factor,
            "notices": notices,
        },
        "recommendation": {
            "recommended_route_id": recommendation.recommended_route_id,
            "ranking": recommendation.ranking,
            "reason": recommendation.reason,
            "tradeoff": recommendation.tradeoff,
            "all_blocked": recommendation.all_blocked,
            "warning": recommendation.warning,
        },
        "routes": routes_out,
        "heatmap": {
            "hours": heatmap.hours,
            "start_utc": heatmap.start_utc.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            "points": [{"lat": p.lat, "lon": p.lon} for p in heatmap.points],
            "risk": heatmap.risk,
            "wind": heatmap.wind,
            "rain": heatmap.rain,
            "snow": heatmap.snow,
            "temp_f": heatmap.temp_f,
        },
    }


def weather_provider_lookup(weather_by_coord: dict[Coord, Any], key: Coord) -> Any | None:
    return weather_by_coord.get(key)
