from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

from apps.routing.domain.geometry import (
    haversine_mi,
    rescale_segments,
    segment_distances_from_geometry,
    snap_coord,
)
from apps.routing.domain.types import (
    Coord,
    HourlySeries,
    Place,
    Route,
    RoutePoint,
    WeatherSample,
)
from apps.routing.providers.base import (
    GeocodingProvider,
    RoutingProvider,
    WeatherProvider,
)

# Deterministic US city fixtures for dev/testing without a Mapbox key.
_FAKE_PLACES: list[Place] = [
    Place("place.chicago", "Chicago, Illinois, United States", 41.8781, -87.6298),
    Place("place.denver", "Denver, Colorado, United States", 39.7392, -104.9903),
    Place("place.dallas", "Dallas, Texas, United States", 32.7767, -96.7970),
    Place("place.houston", "Houston, Texas, United States", 29.7604, -95.3698),
    Place("place.la", "Los Angeles, California, United States", 34.0522, -118.2437),
    Place("place.ny", "New York, New York, United States", 40.7128, -74.0060),
    Place("place.seattle", "Seattle, Washington, United States", 47.6062, -122.3321),
    Place("place.miami", "Miami, Florida, United States", 25.7617, -80.1918),
    Place("place.atlanta", "Atlanta, Georgia, United States", 33.7490, -84.3880),
    Place("place.omaha", "Omaha, Nebraska, United States", 41.2565, -95.9345),
    Place("place.kc", "Kansas City, Missouri, United States", 39.0997, -94.5786),
    Place("place.slc", "Salt Lake City, Utah, United States", 40.7608, -111.8910),
    Place("place.phoenix", "Phoenix, Arizona, United States", 33.4484, -112.0740),
    Place("place.minneapolis", "Minneapolis, Minnesota, United States", 44.9778, -93.2650),
    Place("place.boston", "Boston, Massachusetts, United States", 42.3601, -71.0589),
    Place("place.detroit", "Detroit, Michigan, United States", 42.3314, -83.0458),
]


def _make_arc_geometry(
    origin: Coord,
    destination: Coord,
    lateral_factor: float,
    steps: int = 40,
) -> list[RoutePoint]:
    dlat = destination.lat - origin.lat
    dlon = destination.lon - origin.lon
    length = math.hypot(dlat, dlon) or 1.0
    perp_lat = -dlon / length
    perp_lon = dlat / length
    offset = length * lateral_factor

    pts: list[RoutePoint] = []
    for i in range(steps + 1):
        t = i / steps
        arch = math.sin(math.pi * t) * offset
        lat = origin.lat + dlat * t + perp_lat * arch
        lon = origin.lon + dlon * t + perp_lon * arch
        pts.append(RoutePoint(lat=round(lat, 5), lon=round(lon, 5)))
    return pts


def _estimate_utc_offset_seconds(lon: float) -> int:
    if lon > -84.5:
        return -18000  # ET (-5)
    if lon > -100.0:
        return -21600  # CT (-6)
    if lon > -114.0:
        return -25200  # MT (-7)
    return -28800  # PT (-8)


class FakeRoutingProvider(RoutingProvider):
    """Returns 3 deterministic corridor routes between origin and destination."""

    def get_routes(
        self,
        origin: Coord,
        destination: Coord,
        depart_at: datetime,
    ) -> list[Route]:
        straight_mi = max(
            5.0,
            haversine_mi(origin.lat, origin.lon, destination.lat, destination.lon),
        )
        specs = [
            ("route-1", "Northern Expressway (Fastest)", 0.0, 1.08, 63.0),
            ("route-2", "Central Corridor (Scenic)", -0.16, 1.15, 59.0),
            ("route-3", "Southern Bypass (Lowland)", 0.22, 1.22, 60.0),
        ]
        routes: list[Route] = []
        for route_id, summary, arc, dist_mult, speed_mph in specs:
            geom = _make_arc_geometry(origin, destination, lateral_factor=arc, steps=44)
            raw_seg = segment_distances_from_geometry(geom)
            distance_mi = round(straight_mi * dist_mult, 1)
            seg_dist = rescale_segments(raw_seg, distance_mi)
            duration_s = round((distance_mi / speed_mph) * 3600.0)
            seg_dur = rescale_segments(seg_dist, float(duration_s))
            routes.append(
                Route(
                    id=route_id,
                    geometry=geom,
                    distance_mi=distance_mi,
                    duration_s=float(duration_s),
                    segment_distance_mi=seg_dist,
                    segment_duration_s=seg_dur,
                    summary=summary,
                )
            )
        return routes


class FakeGeocodingProvider(GeocodingProvider):
    def search(self, query: str, limit: int = 5) -> list[Place]:
        q = query.strip().lower()
        if not q:
            return []
        matches = [p for p in _FAKE_PLACES if q in p.label.lower()]
        return matches[:limit]


class FakeWeatherProvider(WeatherProvider):
    """Deterministic weather with a moving storm cell to exercise risk & load rules."""

    def get_hourly(
        self,
        points: list[Coord],
        start: datetime,
        end: datetime,
    ) -> dict[Coord, HourlySeries]:
        start_hr = start.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
        end_hr = end.astimezone(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        total_hours = max(49, int((end_hr - start_hr).total_seconds() // 3600) + 1)

        if not points:
            return {}

        lats = [p.lat for p in points]
        lons = [p.lon for p in points]
        lat_center = (min(lats) + max(lats)) / 2.0
        lon_center = (min(lons) + max(lons)) / 2.0

        # Place storm cell along the northern/middle arc so route 1 hits strong wind/snow
        # while the southern bypass stays calmer.
        storm_base_lat = lat_center + 0.55
        storm_base_lon = lon_center - 1.2

        result: dict[Coord, HourlySeries] = {}
        for raw_pt in points:
            pt = snap_coord(raw_pt.lat, raw_pt.lon)
            if pt in result:
                continue
            offset_s = _estimate_utc_offset_seconds(pt.lon)
            samples: list[WeatherSample] = []

            for h in range(total_hours):
                t = start_hr + timedelta(hours=h)
                # Storm slowly drifts east over 48 hours
                storm_lat = storm_base_lat + 0.25 * math.sin(h / 9.0)
                storm_lon = storm_base_lon + 0.08 * h
                dist_deg = math.hypot(pt.lat - storm_lat, pt.lon - storm_lon)
                intensity = math.exp(-(dist_deg**2) / 5.5)

                base_wind = 11.0 + 3.5 * math.sin((h + abs(pt.lon)) / 5.0)
                wind = round(base_wind + 37.5 * intensity, 1)
                gust = round(wind + 6.0 + 10.0 * intensity, 1)

                rain = 0.0
                snow = 0.0
                temp_f = round(36.0 - 0.6 * (pt.lat - 35.0) + 6.0 * math.sin(h / 12.0), 1)
                if intensity > 0.35:
                    if temp_f <= 34.0:
                        snow = round(0.4 + 2.1 * (intensity - 0.35), 2)
                        weather_code = 75 if snow >= 1.0 else 73
                    else:
                        rain = round(0.12 + 0.65 * (intensity - 0.35), 2)
                        weather_code = 65 if rain >= 0.4 else 63
                elif intensity > 0.18:
                    if temp_f <= 34.0:
                        snow = round(0.25 * intensity, 2)
                        weather_code = 71
                    else:
                        rain = round(0.18 * intensity, 2)
                        weather_code = 61
                else:
                    weather_code = 2 if intensity > 0.08 else 1

                samples.append(
                    WeatherSample(
                        time_utc=t,
                        wind_mph=wind,
                        gust_mph=gust,
                        rain_in_hr=rain,
                        snow_in_hr=snow,
                        temp_f=temp_f,
                        weather_code=weather_code,
                        utc_offset_seconds=offset_s,
                    )
                )

            result[pt] = HourlySeries(samples=tuple(samples), utc_offset_seconds=offset_s)
        return result
