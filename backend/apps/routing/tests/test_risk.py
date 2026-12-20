from __future__ import annotations

from datetime import UTC, datetime

import pytest

from apps.routing.domain.risk import assess
from apps.routing.domain.types import RiskLevel, WeatherSample


def _sample(
    wind: float = 0.0,
    gust: float = 0.0,
    rain: float = 0.0,
    snow: float = 0.0,
) -> WeatherSample:
    return WeatherSample(
        time_utc=datetime(2026, 12, 22, 12, 0, tzinfo=UTC),
        wind_mph=wind,
        gust_mph=gust,
        rain_in_hr=rain,
        snow_in_hr=snow,
        temp_f=32.0,
        weather_code=1,
        utc_offset_seconds=0,
    )


@pytest.mark.parametrize(
    ("wind", "expected"),
    [
        (24.9, RiskLevel.LOW),
        (25.0, RiskLevel.MODERATE),
        (34.9, RiskLevel.MODERATE),
        (35.0, RiskLevel.HIGH),
        (44.9, RiskLevel.HIGH),
        (45.0, RiskLevel.SEVERE),
        (54.9, RiskLevel.SEVERE),
        (55.0, RiskLevel.NO_TRAVEL),
    ],
)
def test_wind_thresholds(wind: float, expected: RiskLevel) -> None:
    res = assess(_sample(wind=wind), load_lb=10_000)
    assert res.wind_level == expected
    assert res.level == expected


@pytest.mark.parametrize(
    ("rain", "expected"),
    [
        (0.09, RiskLevel.LOW),
        (0.10, RiskLevel.MODERATE),
        (0.24, RiskLevel.MODERATE),
        (0.25, RiskLevel.HIGH),
        (0.49, RiskLevel.HIGH),
        (0.50, RiskLevel.SEVERE),
        (1.00, RiskLevel.SEVERE),
        (1.01, RiskLevel.NO_TRAVEL),
    ],
)
def test_rain_thresholds(rain: float, expected: RiskLevel) -> None:
    res = assess(_sample(rain=rain), load_lb=10_000)
    assert res.rain_level == expected
    assert res.level == expected


@pytest.mark.parametrize(
    ("snow", "expected"),
    [
        (0.4, RiskLevel.LOW),
        (0.5, RiskLevel.MODERATE),
        (0.99, RiskLevel.MODERATE),
        (1.0, RiskLevel.HIGH),
        (1.99, RiskLevel.HIGH),
        (2.0, RiskLevel.SEVERE),
        (3.0, RiskLevel.SEVERE),
        (3.01, RiskLevel.NO_TRAVEL),
    ],
)
def test_snow_thresholds(snow: float, expected: RiskLevel) -> None:
    res = assess(_sample(snow=snow), load_lb=10_000)
    assert res.snow_level == expected
    assert res.level == expected


def test_load_rules() -> None:
    # 45-54 mph boundary: strictly > 30,000 lb triggers NO_TRAVEL
    at_limit = assess(_sample(wind=50.0), load_lb=30_000)
    assert at_limit.level == RiskLevel.SEVERE

    over_limit = assess(_sample(wind=50.0), load_lb=30_001)
    assert over_limit.level == RiskLevel.NO_TRAVEL
    assert any("30,000 lb" in d for d in over_limit.drivers)

    # 35-44 mph boundary: strictly > 40,000 lb raises to SEVERE
    at_40k = assess(_sample(wind=40.0), load_lb=40_000)
    assert at_40k.level == RiskLevel.HIGH

    over_40k = assess(_sample(wind=40.0), load_lb=40_001)
    assert over_40k.level == RiskLevel.SEVERE
    assert any("40,000 lb" in d for d in over_40k.drivers)

    # >= 55 mph is always NO_TRAVEL regardless of load
    light_extreme = assess(_sample(wind=56.0), load_lb=1_000)
    assert light_extreme.level == RiskLevel.NO_TRAVEL


def test_combined_max_and_load_never_lowers() -> None:
    # Rain Severe + Wind High + 45,000 lb -> Severe
    res = assess(_sample(wind=40.0, rain=0.60), load_lb=45_000)
    assert res.level == RiskLevel.SEVERE

    # Light wind + heavy snow -> snow decides
    snow_res = assess(_sample(wind=5.0, snow=3.5), load_lb=10_000)
    assert snow_res.level == RiskLevel.NO_TRAVEL
    assert snow_res.snow_level == RiskLevel.NO_TRAVEL

    # Gust metric switch
    gust_res = assess(_sample(wind=20.0, gust=48.0), load_lb=35_000, wind_metric="gust")
    assert gust_res.level == RiskLevel.NO_TRAVEL
