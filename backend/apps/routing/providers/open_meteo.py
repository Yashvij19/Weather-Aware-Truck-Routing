from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

import httpx
from django.core.cache import cache

from apps.routing.domain.geometry import snap_coord
from apps.routing.domain.types import Coord, HourlySeries, WeatherSample
from apps.routing.providers.base import ProviderError, WeatherProvider

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
CHUNK_SIZE = 50
MAX_WORKERS = 6


def _opt_float(values: list[float | None], idx: int) -> float | None:
    if idx < len(values):
        v = values[idx]
        if v is not None:
            return float(v)
    return None


def _opt_int(values: list[int | None], idx: int) -> int | None:
    if idx < len(values):
        v = values[idx]
        if v is not None:
            return int(v)
    return None


def _parse_open_meteo_entry(entry: dict[str, Any]) -> HourlySeries:
    offset_s = int(entry.get("utc_offset_seconds", 0) or 0)
    hourly = entry.get("hourly") or {}
    times: list[str] = hourly.get("time") or []
    winds: list[float | None] = hourly.get("wind_speed_10m") or []
    gusts: list[float | None] = hourly.get("wind_gusts_10m") or []
    rains: list[float | None] = hourly.get("rain") or []
    showers: list[float | None] = hourly.get("showers") or []
    snows: list[float | None] = hourly.get("snowfall") or []
    codes: list[int | None] = hourly.get("weather_code") or []
    temps: list[float | None] = hourly.get("temperature_2m") or []

    samples: list[WeatherSample] = []
    for i, ts in enumerate(times):
        dt = datetime.fromisoformat(ts).replace(tzinfo=UTC)
        wind = _opt_float(winds, i)
        wind_val = wind if wind is not None else 0.0
        gust = _opt_float(gusts, i)
        gust_val = gust if gust is not None else wind_val
        rain = _opt_float(rains, i)
        shower = _opt_float(showers, i)
        snow = _opt_float(snows, i)
        temp_val = _opt_float(temps, i)
        code_val = _opt_int(codes, i)
        samples.append(
            WeatherSample(
                time_utc=dt,
                wind_mph=wind_val,
                gust_mph=gust_val,
                rain_in_hr=round((rain or 0.0) + (shower or 0.0), 2),
                snow_in_hr=round(snow or 0.0, 2),
                temp_f=temp_val,
                weather_code=code_val,
                utc_offset_seconds=offset_s,
            )
        )
    return HourlySeries(samples=tuple(samples), utc_offset_seconds=offset_s)


class OpenMeteoWeatherProvider(WeatherProvider):
    """Batched, parallel Open-Meteo Forecast client with 0.1-deg grid snapping & caching."""

    def __init__(
        self,
        cache_ttl_s: int = 1800,
        timeout_s: float = 8.0,
    ) -> None:
        self.cache_ttl_s = cache_ttl_s
        self.timeout_s = timeout_s

    def _fetch_chunk(
        self,
        coords: list[Coord],
        start_date: str,
        end_date: str,
    ) -> dict[Coord, HourlySeries]:
        params = {
            "latitude": ",".join(f"{c.lat:.1f}" for c in coords),
            "longitude": ",".join(f"{c.lon:.1f}" for c in coords),
            "hourly": (
                "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall,"
                "weather_code,temperature_2m"
            ),
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "temperature_unit": "fahrenheit",
            "timezone": "GMT",
            "start_date": start_date,
            "end_date": end_date,
        }

        last_exc: Exception | None = None
        for attempt in range(2):
            t0 = time.monotonic()
            try:
                with httpx.Client(timeout=self.timeout_s) as client:
                    resp = client.get(OPEN_METEO_URL, params=params)
                    resp.raise_for_status()
                    payload = resp.json()
                elapsed_ms = (time.monotonic() - t0) * 1000.0
                logger.info(
                    "open_meteo_batch ms=%.1f points=%d attempt=%d",
                    elapsed_ms,
                    len(coords),
                    attempt + 1,
                )
                break
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                logger.warning("Open-Meteo attempt %d failed: %s", attempt + 1, exc)
                if attempt == 0:
                    time.sleep(0.4)
        else:
            raise ProviderError(
                "weather_provider_error",
                "Failed to fetch weather forecasts from Open-Meteo.",
            ) from last_exc

        entries = payload if isinstance(payload, list) else [payload]
        if len(entries) != len(coords):
            raise ProviderError(
                "weather_provider_error",
                "Weather provider returned an unexpected number of coordinate series.",
            )

        out: dict[Coord, HourlySeries] = {}
        for coord, entry in zip(coords, entries, strict=True):
            series = _parse_open_meteo_entry(entry)
            out[coord] = series
            cache.set(
                f"weather:{coord.lat:.1f}:{coord.lon:.1f}:{start_date}:{end_date}",
                series,
                timeout=self.cache_ttl_s,
            )
        return out

    def get_hourly(
        self,
        points: list[Coord],
        start: datetime,
        end: datetime,
    ) -> dict[Coord, HourlySeries]:
        if not points:
            return {}

        start_date = start.astimezone(UTC).strftime("%Y-%m-%d")
        end_date = end.astimezone(UTC).strftime("%Y-%m-%d")

        unique_snapped = list(dict.fromkeys(snap_coord(p.lat, p.lon) for p in points))
        results: dict[Coord, HourlySeries] = {}
        misses: list[Coord] = []

        for coord in unique_snapped:
            key = f"weather:{coord.lat:.1f}:{coord.lon:.1f}:{start_date}:{end_date}"
            cached = cache.get(key)
            if cached is not None:
                results[coord] = cached
            else:
                misses.append(coord)

        if not misses:
            return results

        chunks = [misses[i : i + CHUNK_SIZE] for i in range(0, len(misses), CHUNK_SIZE)]
        logger.info(
            "open_meteo_cache hit=%d miss=%d chunks=%d",
            len(unique_snapped) - len(misses),
            len(misses),
            len(chunks),
        )

        if len(chunks) == 1:
            results.update(self._fetch_chunk(chunks[0], start_date, end_date))
        else:
            with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(chunks))) as pool:
                futures = [
                    pool.submit(self._fetch_chunk, chunk, start_date, end_date)
                    for chunk in chunks
                ]
                for future in futures:
                    results.update(future.result())

        return results
