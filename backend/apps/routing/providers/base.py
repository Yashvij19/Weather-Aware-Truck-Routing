from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from apps.routing.domain.types import Coord, HourlySeries, Place, Route


class ProviderError(Exception):
    """Raised when an external routing, geocoding, or weather provider fails."""

    def __init__(self, code: str, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class RoutingProvider(ABC):
    @abstractmethod
    def get_routes(
        self,
        origin: Coord,
        destination: Coord,
        depart_at: datetime,
    ) -> list[Route]:
        """Return 1 to 3 routes, primary first."""


class GeocodingProvider(ABC):
    @abstractmethod
    def search(self, query: str, limit: int = 5) -> list[Place]:
        """Return matching place candidates for autocomplete."""


class WeatherProvider(ABC):
    @abstractmethod
    def get_hourly(
        self,
        points: list[Coord],
        start: datetime,
        end: datetime,
    ) -> dict[Coord, HourlySeries]:
        """Return hourly weather series keyed by snapped Coord covering [start, end]."""
