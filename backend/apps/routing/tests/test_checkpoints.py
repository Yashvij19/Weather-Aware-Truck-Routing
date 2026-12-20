from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from apps.routing.domain.checkpoints import (
    build_checkpoint_distances,
    resolve_interval,
    sample_at,
    sample_checkpoints,
)
from apps.routing.domain.types import HourlySeries, Route, RoutePoint, WeatherSample


@pytest.mark.parametrize(
    ("distance_mi", "requested", "expected"),
    [
        (149.9, "auto", 10),
        (150.0, "auto", 25),
        (600.0, "auto", 25),
        (600.1, "auto", 50),
        (500.0, 10, 10),
        (100.0, "50", 50),
    ],
)
def test_resolve_interval(distance_mi: float, requested: str | int, expected: int) -> None:
    assert resolve_interval(distance_mi, requested) == expected


def test_last_gap_rule() -> None:
    # 105 mi with 25 mi interval -> 0, 25, 50, 75, 105 (100 dropped because gap=5 < 6.25)
    assert build_checkpoint_distances(105.0, 25) == [0.0, 25.0, 50.0, 75.0, 105.0]
    # 110 mi with 25 mi interval -> 0, 25, 50, 75, 100, 110 (gap=10 >= 6.25)
    assert build_checkpoint_distances(110.0, 25) == [0.0, 25.0, 50.0, 75.0, 100.0, 110.0]


def test_sample_checkpoints_eta_monotonic() -> None:
    route = Route(
        id="route-1",
        geometry=[
            RoutePoint(lat=40.0, lon=-90.0),
            RoutePoint(lat=40.0, lon=-89.0),
            RoutePoint(lat=40.0, lon=-88.0),
        ],
        distance_mi=100.0,
        duration_s=7200.0,
        segment_distance_mi=[50.0, 50.0],
        segment_duration_s=[1800.0, 5400.0],  # first half faster than second half
        summary="Test",
    )
    depart = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
    cps = sample_checkpoints(route, interval_mi=25, depart_at_utc=depart)

    assert cps[0].distance_mi == 0.0
    assert cps[-1].distance_mi == 100.0
    assert cps[0].eta_utc == depart
    assert cps[-1].eta_utc == depart + timedelta(seconds=7200)
    # At mile 50, ETA should be +30 min (not +60 min constant speed)
    assert cps[2].distance_mi == 50.0
    assert cps[2].eta_utc == depart + timedelta(seconds=1800)

    for prev, curr in zip(cps[:-1], cps[1:], strict=True):
        assert curr.eta_utc > prev.eta_utc


def test_sample_at_interpolation_and_bounds() -> None:
    t0 = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
    t1 = t0 + timedelta(hours=1)
    series = HourlySeries(
        samples=(
            WeatherSample(
                t0,
                wind_mph=10.0,
                gust_mph=15.0,
                rain_in_hr=0.0,
                snow_in_hr=0.0,
                temp_f=40.0,
                weather_code=1,
                utc_offset_seconds=-21600,
            ),
            WeatherSample(
                t1,
                wind_mph=30.0,
                gust_mph=45.0,
                rain_in_hr=0.4,
                snow_in_hr=0.0,
                temp_f=36.0,
                weather_code=63,
                utc_offset_seconds=-21600,
            ),
        ),
        utc_offset_seconds=-21600,
    )
    mid = sample_at(series, t0 + timedelta(minutes=30))
    assert mid is not None
    assert mid.wind_mph == 20.0
    assert mid.gust_mph == 30.0
    assert mid.rain_in_hr == 0.4  # nearest hour at w=0.5 goes to s1
    assert mid.temp_f == 38.0

    assert sample_at(series, t0 - timedelta(minutes=1)) is None
    assert sample_at(series, t1 + timedelta(minutes=1)) is None
