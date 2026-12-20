from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return self.name.lower()


@dataclass(frozen=True)
class Coord:
    lat: float
    lon: float


@dataclass(frozen=True)
class Place:
    id: str
    label: str
    lat: float
    lon: float


@dataclass(frozen=True)
class RoutePoint:
    lat: float
    lon: float


@dataclass(frozen=True)
class WeatherSample:
    time_utc: datetime
    wind_mph: float
    gust_mph: float
    rain_in_hr: float
    snow_in_hr: float
    temp_f: float | None
    weather_code: int | None
    utc_offset_seconds: int = 0


@dataclass(frozen=True)
class HourlySeries:
    samples: tuple[WeatherSample, ...]
    utc_offset_seconds: int = 0


@dataclass(frozen=True)
class RiskAssessment:
    level: RiskLevel
    wind_level: RiskLevel
    rain_level: RiskLevel
    snow_level: RiskLevel
    drivers: list[str] = field(default_factory=list)


@dataclass
class Route:
    id: str
    geometry: list[RoutePoint]
    distance_mi: float
    duration_s: float
    segment_distance_mi: list[float]
    segment_duration_s: list[float]
    summary: str


@dataclass
class Checkpoint:
    index: int
    lat: float
    lon: float
    distance_mi: float
    eta_utc: datetime
    mile_marker: int
    utc_offset_seconds: int = 0
    weather: WeatherSample | None = None
    assessment: RiskAssessment | None = None


@dataclass
class RouteMetrics:
    distance_mi: float
    duration_s: float
    departure_utc: datetime
    arrival_utc: datetime
    miles_by_level: dict[RiskLevel, float]
    unknown_miles: float
    avg_risk: float
    max_level: RiskLevel | None
    worst_checkpoint_index: int | None


@dataclass
class ScoredRoute:
    route: Route
    checkpoints: list[Checkpoint]
    metrics: RouteMetrics
    labels: list[str] = field(default_factory=list)


@dataclass
class Recommendation:
    recommended_route_id: str
    ranking: list[str]
    reason: str
    tradeoff: dict[str, float | int]
    all_blocked: bool
    warning: str | None


@dataclass
class HeatmapData:
    hours: int
    start_utc: datetime
    points: list[Coord]
    risk: list[list[int]]
    wind: list[list[float]]
    rain: list[list[float]]
    snow: list[list[float]]
    temp_f: list[list[float | None]]
