from __future__ import annotations

from datetime import UTC, datetime, timedelta

from apps.routing.domain.heatmap import (
    HEATMAP_HOURS,
    build_heatmap_data,
    select_corridor_points,
)
from apps.routing.domain.types import Coord, HourlySeries, Route, RoutePoint, WeatherSample


def test_heatmap_lengths_and_assessment() -> None:
    start = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
    route = Route(
        id="route-1",
        geometry=[RoutePoint(41.8, -87.6), RoutePoint(41.8, -86.6)],
        distance_mi=50.0,
        duration_s=3600.0,
        segment_distance_mi=[50.0],
        segment_duration_s=[3600.0],
        summary="Test",
    )
    pts = select_corridor_points([route], spacing_mi=20.0)
    assert len(pts) >= 2
    assert len(pts) <= 150

    weather: dict[Coord, HourlySeries] = {}
    for pt in pts:
        samples = tuple(
            WeatherSample(
                time_utc=start + timedelta(hours=h),
                wind_mph=40.0 if h == 10 else 12.0,
                gust_mph=50.0,
                rain_in_hr=0.0,
                snow_in_hr=0.0,
                temp_f=30.0,
                weather_code=2,
                utc_offset_seconds=-21600,
            )
            for h in range(HEATMAP_HOURS)
        )
        weather[pt] = HourlySeries(samples=samples, utc_offset_seconds=-21600)

    hm = build_heatmap_data(pts, weather, start_utc=start, load_lb=42_000)
    assert hm.hours == 49
    for row in hm.risk:
        assert len(row) == 49
        # 40 mph with 42,000 lb -> Severe (3)
        assert row[10] == 3
        assert row[0] == 0
