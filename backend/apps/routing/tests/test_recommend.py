from __future__ import annotations

from datetime import UTC, datetime, timedelta

from apps.routing.domain.recommend import recommend_routes
from apps.routing.domain.types import RiskLevel, Route, RouteMetrics, RoutePoint, ScoredRoute


def _scored(
    route_id: str,
    *,
    no_travel: float = 0.0,
    severe: float = 0.0,
    high: float = 0.0,
    avg_risk: float = 0.0,
    duration_s: float = 3600.0,
    distance_mi: float = 100.0,
) -> ScoredRoute:
    depart = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
    route = Route(
        id=route_id,
        geometry=[RoutePoint(40.0, -90.0), RoutePoint(40.0, -88.0)],
        distance_mi=distance_mi,
        duration_s=duration_s,
        segment_distance_mi=[distance_mi],
        segment_duration_s=[duration_s],
        summary=route_id,
    )
    metrics = RouteMetrics(
        distance_mi=distance_mi,
        duration_s=duration_s,
        departure_utc=depart,
        arrival_utc=depart + timedelta(seconds=duration_s),
        miles_by_level={
            RiskLevel.LOW: max(0.0, distance_mi - no_travel - severe - high),
            RiskLevel.MODERATE: 0.0,
            RiskLevel.HIGH: high,
            RiskLevel.SEVERE: severe,
            RiskLevel.NO_TRAVEL: no_travel,
        },
        unknown_miles=0.0,
        avg_risk=avg_risk,
        max_level=RiskLevel.NO_TRAVEL if no_travel else RiskLevel.LOW,
        worst_checkpoint_index=0,
    )
    return ScoredRoute(route=route, checkpoints=[], metrics=metrics)


def test_severe_beats_faster() -> None:
    r1 = _scored("route-1", severe=30.0, duration_s=3600.0)
    r2 = _scored("route-2", severe=0.0, duration_s=6120.0)
    rec = recommend_routes([r1, r2])
    assert rec.recommended_route_id == "route-2"
    assert "Severe" in rec.reason
    assert rec.tradeoff["vs_fastest_extra_minutes"] == 42
    assert "Fastest" in r1.labels
    assert "Recommended" in r2.labels
    assert "Safest" in r2.labels


def test_no_travel_beats_everything() -> None:
    r1 = _scored("route-1", no_travel=5.0, severe=0.0, duration_s=1800.0)
    r2 = _scored("route-2", no_travel=0.0, severe=40.0, duration_s=7200.0)
    rec = recommend_routes([r1, r2])
    assert rec.recommended_route_id == "route-2"
    assert not rec.all_blocked
    assert "No Travel" in rec.reason


def test_all_blocked_warning() -> None:
    r1 = _scored("route-1", no_travel=20.0)
    r2 = _scored("route-2", no_travel=5.0)
    rec = recommend_routes([r1, r2])
    assert rec.all_blocked is True
    assert rec.warning is not None
    assert rec.recommended_route_id == "route-2"


def test_tolerance_tiebreak_to_duration() -> None:
    # Difference of 0.5 mi severe is within 1.0 mi tolerance -> duration decides
    r1 = _scored("route-1", severe=10.5, duration_s=3600.0)
    r2 = _scored("route-2", severe=10.0, duration_s=5400.0)
    rec = recommend_routes([r1, r2])
    assert rec.recommended_route_id == "route-1"
