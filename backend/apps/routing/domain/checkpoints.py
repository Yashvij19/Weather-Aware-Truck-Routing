from __future__ import annotations

from datetime import datetime, timedelta

from apps.routing.domain.geometry import (
    cumulative_distances,
    point_at_distance,
    rescale_segments,
    segment_distances_from_geometry,
    value_at_distance,
)
from apps.routing.domain.types import Checkpoint, HourlySeries, Route, WeatherSample


def resolve_interval(distance_mi: float, requested: str | int) -> int:
    """Resolve checkpoint spacing interval in miles (A1)."""
    if requested != "auto":
        interval = int(requested)
        if interval not in (10, 25, 50):
            raise ValueError(f"Unsupported checkpoint interval: {requested}")
        return interval
    if distance_mi < 150.0:
        return 10
    if distance_mi <= 600.0:
        return 25
    return 50


def build_checkpoint_distances(total_mi: float, interval_mi: int) -> list[float]:
    """Generate monotonically increasing checkpoint distances including 0 and total_mi."""
    if total_mi <= 0.0:
        return [0.0]

    distances: list[float] = [0.0]
    d = float(interval_mi)
    while d < total_mi:
        distances.append(d)
        d += interval_mi

    # Drop the last intermediate checkpoint if the final gap is < 25% of interval.
    if len(distances) > 1 and (total_mi - distances[-1]) < (0.25 * interval_mi):
        distances.pop()

    distances.append(total_mi)
    return distances


def sample_checkpoints(
    route: Route,
    interval_mi: int,
    depart_at_utc: datetime,
    truck_duration_factor: float = 1.0,
) -> list[Checkpoint]:
    """Place checkpoints along a route using cumulative polyline distance and duration."""
    if not route.geometry:
        return []

    raw_seg_dist = (
        route.segment_distance_mi
        if len(route.segment_distance_mi) == len(route.geometry) - 1
        else segment_distances_from_geometry(route.geometry)
    )
    seg_dist = rescale_segments(raw_seg_dist, route.distance_mi)

    raw_seg_dur = (
        route.segment_duration_s
        if len(route.segment_duration_s) == len(route.geometry) - 1
        else seg_dist
    )
    seg_dur = rescale_segments(raw_seg_dur, route.duration_s)

    cum_dist = cumulative_distances(seg_dist)
    cum_dur = cumulative_distances(seg_dur)

    distances = build_checkpoint_distances(route.distance_mi, interval_mi)
    checkpoints: list[Checkpoint] = []
    for idx, dist_mi in enumerate(distances):
        pt = point_at_distance(route.geometry, cum_dist, dist_mi)
        eta_s = value_at_distance(cum_dist, cum_dur, dist_mi) * truck_duration_factor
        eta_utc = depart_at_utc + timedelta(seconds=eta_s)
        checkpoints.append(
            Checkpoint(
                index=idx,
                lat=pt.lat,
                lon=pt.lon,
                distance_mi=round(dist_mi, 2),
                eta_utc=eta_utc,
                mile_marker=round(dist_mi),
            )
        )
    return checkpoints


def sample_at(series: HourlySeries | None, t_utc: datetime) -> WeatherSample | None:
    """Interpolate weather at t_utc: wind/gust linearly, rain/snow nearest hour (A12)."""
    if series is None or not series.samples:
        return None

    samples = series.samples
    first_t = samples[0].time_utc
    last_t = samples[-1].time_utc
    if t_utc < first_t or t_utc > last_t:
        return None

    elapsed_hours = (t_utc - first_t).total_seconds() / 3600.0
    h0 = int(elapsed_hours)
    if h0 >= len(samples) - 1:
        return samples[-1]

    h1 = h0 + 1
    w = elapsed_hours - h0
    s0 = samples[h0]
    s1 = samples[h1]
    nearest = s0 if w < 0.5 else s1

    temp_f: float | None
    if s0.temp_f is not None and s1.temp_f is not None:
        temp_f = round(s0.temp_f + (s1.temp_f - s0.temp_f) * w, 1)
    else:
        temp_f = nearest.temp_f

    return WeatherSample(
        time_utc=t_utc,
        wind_mph=round(s0.wind_mph + (s1.wind_mph - s0.wind_mph) * w, 1),
        gust_mph=round(s0.gust_mph + (s1.gust_mph - s0.gust_mph) * w, 1),
        rain_in_hr=nearest.rain_in_hr,
        snow_in_hr=nearest.snow_in_hr,
        temp_f=temp_f,
        weather_code=nearest.weather_code,
        utc_offset_seconds=series.utc_offset_seconds,
    )
