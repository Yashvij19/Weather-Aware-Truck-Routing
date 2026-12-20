from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx
import polyline
import respx
from django.core.cache import cache

from apps.routing.domain.types import Coord
from apps.routing.providers.mapbox import MapboxRoutingProvider
from apps.routing.providers.open_meteo import OPEN_METEO_URL, OpenMeteoWeatherProvider


@respx.mock
def test_mapbox_parsing_and_unit_conversion() -> None:
    geom = polyline.encode([(41.88, -87.63), (41.50, -88.00)], precision=6)
    respx.get(url__startswith="https://api.mapbox.com/directions/v5/mapbox/driving/").mock(
        return_value=httpx.Response(
            200,
            json={
                "code": "Ok",
                "routes": [
                    {
                        "geometry": geom,
                        "distance": 16093.44,  # exactly 10.0 mi
                        "duration": 900.0,
                        "legs": [
                            {
                                "summary": "I-80 W",
                                "annotation": {"distance": [16093.44], "duration": [900.0]},
                            }
                        ],
                    }
                ],
            },
        )
    )
    provider = MapboxRoutingProvider(access_token="test-token")
    routes = provider.get_routes(
        Coord(41.88, -87.63),
        Coord(41.50, -88.00),
        datetime(2026, 12, 22, 12, 0, tzinfo=UTC),
    )
    assert routes[0].distance_mi == 10.0
    assert routes[0].duration_s == 900.0
    assert len(routes[0].geometry) == 2


@respx.mock
def test_open_meteo_chunking_and_cache_hit() -> None:
    cache.clear()
    coords = [Coord(40.0 + i * 0.1, -90.0) for i in range(52)]
    start = datetime(2026, 12, 22, 0, 0, tzinfo=UTC)
    end = start + timedelta(hours=2)

    def _handler(request: httpx.Request) -> httpx.Response:
        lats = request.url.params["latitude"].split(",")
        entries = [
            {
                "utc_offset_seconds": -21600,
                "hourly": {
                    "time": ["2026-12-22T00:00", "2026-12-22T01:00"],
                    "wind_speed_10m": [15.0, 20.0],
                    "wind_gusts_10m": [22.0, 28.0],
                    "rain": [0.0, 0.1],
                    "showers": [0.0, 0.05],
                    "snowfall": [0.0, 0.0],
                    "weather_code": [1, 61],
                    "temperature_2m": [35.0, 34.0],
                },
            }
            for _ in lats
        ]
        return httpx.Response(200, json=entries)

    route = respx.get(OPEN_METEO_URL).mock(side_effect=_handler)
    provider = OpenMeteoWeatherProvider(cache_ttl_s=300)
    res1 = provider.get_hourly(coords, start, end)
    assert len(res1) == 52
    assert route.call_count == 2  # 50 + 2 chunking
    first = next(iter(res1.values()))
    assert first.samples[1].rain_in_hr == 0.15  # rain + showers combined

    # Second call hits cache with zero new HTTP requests
    res2 = provider.get_hourly(coords, start, end)
    assert len(res2) == 52
    assert route.call_count == 2
