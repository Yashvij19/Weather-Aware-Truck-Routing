from __future__ import annotations

import logging
import math
import time
from datetime import datetime
from typing import Any

import httpx
import polyline
from django.core.cache import cache

from apps.routing.domain.geometry import (
    rescale_segments,
    route_overlap_ratio,
    segment_distances_from_geometry,
)
from apps.routing.domain.types import Coord, Place, Route, RoutePoint
from apps.routing.providers.base import GeocodingProvider, ProviderError, RoutingProvider

logger = logging.getLogger(__name__)

METERS_PER_MILE = 1609.344
MAPBOX_BASE_URL = "https://api.mapbox.com"
GEOCODE_CACHE_TTL_S = 24 * 3600


def _parse_mapbox_route(raw: dict[str, Any], index: int) -> Route:
    coords = polyline.decode(raw["geometry"], precision=6)
    geometry = [RoutePoint(lat=lat, lon=lon) for lat, lon in coords]
    distance_mi = float(raw["distance"]) / METERS_PER_MILE
    duration_s = float(raw["duration"])

    seg_dist: list[float] = []
    seg_dur: list[float] = []
    for leg in raw.get("legs", []):
        ann = leg.get("annotation") or {}
        if ann.get("distance"):
            seg_dist.extend(float(d) / METERS_PER_MILE for d in ann["distance"])
        if ann.get("duration"):
            seg_dur.extend(float(d) for d in ann["duration"])

    expected_segs = max(0, len(geometry) - 1)
    if len(seg_dist) != expected_segs:
        seg_dist = rescale_segments(segment_distances_from_geometry(geometry), distance_mi)
    else:
        seg_dist = rescale_segments(seg_dist, distance_mi)

    if len(seg_dur) != expected_segs:
        seg_dur = rescale_segments(seg_dist, duration_s)
    else:
        seg_dur = rescale_segments(seg_dur, duration_s)

    summary_parts = [leg.get("summary", "").strip() for leg in raw.get("legs", [])]
    summary = " / ".join(p for p in summary_parts if p) or f"Route {index}"

    return Route(
        id=f"route-{index}",
        geometry=geometry,
        distance_mi=round(distance_mi, 1),
        duration_s=round(duration_s),
        segment_distance_mi=seg_dist,
        segment_duration_s=seg_dur,
        summary=summary,
    )


def _offset_via_waypoint(
    primary: Route,
    side: float,
) -> Coord | None:
    if len(primary.geometry) < 3:
        return None
    mid_idx = len(primary.geometry) // 2
    mid = primary.geometry[mid_idx]
    start = primary.geometry[0]
    end = primary.geometry[-1]
    dlat = end.lat - start.lat
    dlon = end.lon - start.lon
    length = math.hypot(dlat, dlon)
    if length <= 0.0:
        return None
    perp_lat = -dlon / length
    perp_lon = dlat / length
    offset = length * 0.08 * side
    return Coord(lat=mid.lat + perp_lat * offset, lon=mid.lon + perp_lon * offset)


class MapboxRoutingProvider(RoutingProvider):
    """Mapbox Directions API (driving profile) with via-waypoint fallback for 3 options."""

    def __init__(self, access_token: str, timeout_s: float = 10.0) -> None:
        self.access_token = access_token
        self.timeout_s = timeout_s

    def _call_directions(
        self,
        waypoints: list[Coord],
        alternatives: bool = True,
    ) -> list[dict[str, Any]]:
        coord_str = ";".join(f"{c.lon:.6f},{c.lat:.6f}" for c in waypoints)
        url = f"{MAPBOX_BASE_URL}/directions/v5/mapbox/driving/{coord_str}"
        params = {
            "alternatives": "true" if alternatives else "false",
            "geometries": "polyline6",
            "overview": "full",
            "annotations": "distance,duration",
            "steps": "false",
            "access_token": self.access_token,
        }
        t0 = time.monotonic()
        try:
            with httpx.Client(timeout=self.timeout_s) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                payload = resp.json()
        except httpx.HTTPError as exc:
            logger.warning("Mapbox directions request failed: %s", exc)
            raise ProviderError(
                "routing_provider_error",
                "Failed to fetch routes from the routing provider.",
            ) from exc
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        logger.info("mapbox_directions ms=%.1f waypoints=%d", elapsed_ms, len(waypoints))
        if payload.get("code") == "NoRoute" or not payload.get("routes"):
            raise ProviderError(
                "no_route_found",
                "No drivable route was found between the specified locations.",
                status_code=422,
            )
        return list(payload["routes"])

    def get_routes(
        self,
        origin: Coord,
        destination: Coord,
        depart_at: datetime,
    ) -> list[Route]:
        if not self.access_token:
            raise ProviderError(
                "routing_provider_error",
                "MAPBOX_ACCESS_TOKEN is not configured.",
            )

        raw_routes = self._call_directions([origin, destination], alternatives=True)
        routes: list[Route] = [
            _parse_mapbox_route(r, idx + 1) for idx, r in enumerate(raw_routes[:3])
        ]

        # Fallback: generate via-waypoint candidates if fewer than 3 distinct routes returned.
        if len(routes) < 3 and routes:
            for side in (1.0, -1.0):
                if len(routes) >= 3:
                    break
                via = _offset_via_waypoint(routes[0], side)
                if via is None:
                    continue
                try:
                    candidates = self._call_directions(
                        [origin, via, destination],
                        alternatives=False,
                    )
                except ProviderError:
                    continue
                if not candidates:
                    continue
                candidate = _parse_mapbox_route(candidates[0], len(routes) + 1)
                too_similar = any(
                    route_overlap_ratio(candidate.geometry, existing.geometry) > 0.90
                    for existing in routes
                )
                if not too_similar:
                    direction = "north" if side > 0 else "south"
                    candidate.summary = f"Alternate via corridor ({direction})"
                    routes.append(candidate)

        for idx, route in enumerate(routes, start=1):
            route.id = f"route-{idx}"
            if route.summary == f"Route {idx}" and idx == 1:
                route.summary = "Primary (Fastest)"
        return routes[:3]


class MapboxGeocodingProvider(GeocodingProvider):
    """Mapbox forward geocoding autocomplete, cached 24 hours."""

    def __init__(self, access_token: str, timeout_s: float = 6.0) -> None:
        self.access_token = access_token
        self.timeout_s = timeout_s

    def search(self, query: str, limit: int = 5) -> list[Place]:
        cleaned = query.strip()
        if len(cleaned) < 2:
            return []
        if not self.access_token:
            raise ProviderError(
                "routing_provider_error",
                "MAPBOX_ACCESS_TOKEN is not configured.",
            )

        cache_key = f"geocode:{cleaned.lower()}:{limit}"
        cached = cache.get(cache_key)
        if cached is not None:
            return list(cached)

        url = f"{MAPBOX_BASE_URL}/geocoding/v5/mapbox.places/{cleaned}.json"
        params = {
            "country": "us",
            "types": "place,address,poi",
            "autocomplete": "true",
            "limit": str(limit),
            "access_token": self.access_token,
        }
        try:
            with httpx.Client(timeout=self.timeout_s) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                payload = resp.json()
        except httpx.HTTPError as exc:
            logger.warning("Mapbox geocoding failed: %s", exc)
            raise ProviderError(
                "routing_provider_error",
                "Failed to fetch location suggestions.",
            ) from exc

        results: list[Place] = []
        for feat in payload.get("features", [])[:limit]:
            center = feat.get("center") or []
            if len(center) < 2:
                continue
            results.append(
                Place(
                    id=str(feat.get("id", "")),
                    label=str(feat.get("place_name", "")),
                    lat=float(center[1]),
                    lon=float(center[0]),
                )
            )
        cache.set(cache_key, results, timeout=GEOCODE_CACHE_TTL_S)
        return results
