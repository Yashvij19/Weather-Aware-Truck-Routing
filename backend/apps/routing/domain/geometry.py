from __future__ import annotations

import math

from apps.routing.domain.types import Coord, RoutePoint

EARTH_RADIUS_MI = 3958.7613


def haversine_mi(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lon coordinates in statute miles."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_MI * c


def cumulative_distances(values: list[float]) -> list[float]:
    """Return cumulative sum starting with 0.0 (length = len(values) + 1)."""
    cum: list[float] = [0.0]
    total = 0.0
    for v in values:
        total += max(0.0, v)
        cum.append(total)
    return cum


def segment_distances_from_geometry(geometry: list[RoutePoint]) -> list[float]:
    """Compute haversine segment distances for a polyline."""
    if len(geometry) < 2:
        return []
    return [
        haversine_mi(a.lat, a.lon, b.lat, b.lon)
        for a, b in zip(geometry[:-1], geometry[1:], strict=True)
    ]


def rescale_segments(segments: list[float], target_total: float) -> list[float]:
    """Rescale non-negative segment values so their sum matches target_total."""
    if not segments:
        return []
    current_total = sum(segments)
    if current_total <= 0.0 or target_total <= 0.0:
        equal = max(0.0, target_total) / len(segments)
        return [equal] * len(segments)
    scale = target_total / current_total
    return [s * scale for s in segments]


def snap_coord(lat: float, lon: float, grid_deg: float = 0.1) -> Coord:
    """Snap a coordinate to the nearest weather grid cell (default 0.1 deg ~= 7 mi)."""
    inv = 1.0 / grid_deg
    snapped_lat = round(round(lat * inv) / inv, 4)
    snapped_lon = round(round(lon * inv) / inv, 4)
    return Coord(lat=snapped_lat, lon=snapped_lon)


def _find_segment(cum_dist: list[float], distance_mi: float) -> tuple[int, float]:
    """Return (segment_index, fraction_within_segment) for target distance."""
    if len(cum_dist) < 2:
        return 0, 0.0
    if distance_mi <= 0.0:
        return 0, 0.0
    total = cum_dist[-1]
    if distance_mi >= total:
        return len(cum_dist) - 2, 1.0

    lo = 0
    hi = len(cum_dist) - 2
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if cum_dist[mid] <= distance_mi:
            lo = mid
        else:
            hi = mid - 1

    seg_start = cum_dist[lo]
    seg_end = cum_dist[lo + 1]
    seg_len = seg_end - seg_start
    if seg_len <= 0.0:
        return lo, 0.0
    frac = (distance_mi - seg_start) / seg_len
    return lo, max(0.0, min(1.0, frac))


def point_at_distance(
    geometry: list[RoutePoint],
    cum_dist: list[float],
    distance_mi: float,
) -> RoutePoint:
    """Interpolate lat/lon along the polyline at a given cumulative distance."""
    if not geometry:
        raise ValueError("geometry must not be empty")
    if len(geometry) == 1:
        return geometry[0]
    idx, frac = _find_segment(cum_dist, distance_mi)
    a = geometry[idx]
    b = geometry[idx + 1]
    return RoutePoint(
        lat=a.lat + (b.lat - a.lat) * frac,
        lon=a.lon + (b.lon - a.lon) * frac,
    )


def value_at_distance(
    cum_dist: list[float],
    cum_values: list[float],
    distance_mi: float,
) -> float:
    """Linearly interpolate a cumulative quantity (e.g. duration) at distance_mi."""
    if len(cum_dist) < 2 or len(cum_values) < 2:
        return cum_values[-1] if cum_values else 0.0
    idx, frac = _find_segment(cum_dist, distance_mi)
    v0 = cum_values[idx]
    v1 = cum_values[idx + 1]
    return v0 + (v1 - v0) * frac


def route_overlap_ratio(
    a: list[RoutePoint],
    b: list[RoutePoint],
    threshold_mi: float = 1.0,
    max_samples: int = 80,
) -> float:
    """Return fraction of sampled points on route `a` within `threshold_mi` of route `b`."""
    if not a or not b:
        return 0.0

    def sample(pts: list[RoutePoint]) -> list[RoutePoint]:
        if len(pts) <= max_samples:
            return pts
        step = (len(pts) - 1) / (max_samples - 1)
        return [pts[round(i * step)] for i in range(max_samples)]

    sa = sample(a)
    sb = sample(b)
    hits = 0
    for pa in sa:
        if any(haversine_mi(pa.lat, pa.lon, pb.lat, pb.lon) <= threshold_mi for pb in sb):
            hits += 1
    return hits / len(sa)
