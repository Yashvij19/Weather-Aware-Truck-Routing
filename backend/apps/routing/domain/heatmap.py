from __future__ import annotations

from datetime import datetime, timedelta

from apps.routing.domain.checkpoints import sample_at
from apps.routing.domain.geometry import (
    cumulative_distances,
    point_at_distance,
    rescale_segments,
    segment_distances_from_geometry,
    snap_coord,
)
from apps.routing.domain.risk import assess
from apps.routing.domain.types import Coord, HeatmapData, HourlySeries, Route

HEATMAP_HOURS = 49  # hours 0..48 inclusive
MAX_HEATMAP_POINTS = 150


def select_corridor_points(
    routes: list[Route],
    spacing_mi: float = 20.0,
    max_points: int = MAX_HEATMAP_POINTS,
) -> list[Coord]:
    """Select deduplicated 0.1-deg snapped corridor points across all routes."""
    spacing = max(10.0, spacing_mi)

    while True:
        seen: dict[tuple[float, float], Coord] = {}
        for route in routes:
            if not route.geometry:
                continue
            raw_seg = (
                route.segment_distance_mi
                if len(route.segment_distance_mi) == len(route.geometry) - 1
                else segment_distances_from_geometry(route.geometry)
            )
            seg_dist = rescale_segments(raw_seg, route.distance_mi)
            cum_dist = cumulative_distances(seg_dist)

            d = 0.0
            while d < route.distance_mi:
                pt = point_at_distance(route.geometry, cum_dist, d)
                snapped = snap_coord(pt.lat, pt.lon)
                seen[(snapped.lat, snapped.lon)] = snapped
                d += spacing
            end_pt = route.geometry[-1]
            snapped_end = snap_coord(end_pt.lat, end_pt.lon)
            seen[(snapped_end.lat, snapped_end.lon)] = snapped_end

        if len(seen) <= max_points or spacing >= 200.0:
            return list(seen.values())[:max_points]
        spacing *= 1.35


def build_heatmap_data(
    corridor_points: list[Coord],
    weather_by_coord: dict[Coord, HourlySeries],
    start_utc: datetime,
    load_lb: int,
    wind_metric: str = "sustained",
    hours: int = HEATMAP_HOURS,
) -> HeatmapData:
    """Build compact columnar 0..48h heatmap arrays using domain assess()."""
    risk_matrix: list[list[int]] = []
    wind_matrix: list[list[float]] = []
    rain_matrix: list[list[float]] = []
    snow_matrix: list[list[float]] = []
    temp_matrix: list[list[float | None]] = []

    for pt in corridor_points:
        series = weather_by_coord.get(pt)
        risks: list[int] = []
        winds: list[float] = []
        rains: list[float] = []
        snows: list[float] = []
        temps: list[float | None] = []

        for h in range(hours):
            t = start_utc + timedelta(hours=h)
            sample = sample_at(series, t)
            if sample is None:
                risks.append(-1)
                winds.append(0.0)
                rains.append(0.0)
                snows.append(0.0)
                temps.append(None)
                continue
            assessment = assess(sample, load_lb=load_lb, wind_metric=wind_metric)
            risks.append(int(assessment.level))
            winds.append(round(sample.wind_mph, 1))
            rains.append(round(sample.rain_in_hr, 2))
            snows.append(round(sample.snow_in_hr, 2))
            temps.append(round(sample.temp_f, 1) if sample.temp_f is not None else None)

        risk_matrix.append(risks)
        wind_matrix.append(winds)
        rain_matrix.append(rains)
        snow_matrix.append(snows)
        temp_matrix.append(temps)

    return HeatmapData(
        hours=hours,
        start_utc=start_utc,
        points=corridor_points,
        risk=risk_matrix,
        wind=wind_matrix,
        rain=rain_matrix,
        snow=snow_matrix,
        temp_f=temp_matrix,
    )
