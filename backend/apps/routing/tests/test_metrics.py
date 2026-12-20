from __future__ import annotations

from datetime import UTC, datetime, timedelta

from apps.routing.domain.metrics import compute_route_metrics
from apps.routing.domain.types import Checkpoint, RiskAssessment, RiskLevel, Route, RoutePoint


def test_metrics_stretch_ownership_sums_to_total() -> None:
    depart = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
    route = Route(
        id="route-1",
        geometry=[RoutePoint(40.0, -90.0), RoutePoint(40.0, -88.0)],
        distance_mi=100.0,
        duration_s=3600.0,
        segment_distance_mi=[100.0],
        segment_duration_s=[3600.0],
        summary="Test",
    )
    levels = [RiskLevel.LOW, RiskLevel.HIGH, None, RiskLevel.SEVERE, RiskLevel.LOW]
    cps = [
        Checkpoint(
            index=i,
            lat=40.0,
            lon=-90.0 + i * 0.5,
            distance_mi=i * 25.0,
            eta_utc=depart + timedelta(minutes=i * 15),
            mile_marker=i * 25,
            assessment=(
                RiskAssessment(lvl, lvl, RiskLevel.LOW, RiskLevel.LOW, [])
                if lvl is not None
                else None
            ),
        )
        for i, lvl in enumerate(levels)
    ]

    m = compute_route_metrics(route, cps, depart)
    # Stretches: [0,12.5]=12.5 LOW, [12.5,37.5]=25 HIGH, [37.5,62.5]=25 UNKNOWN,
    #            [62.5,87.5]=25 SEVERE, [87.5,100]=12.5 LOW
    assert m.miles_by_level[RiskLevel.LOW] == 25.0
    assert m.miles_by_level[RiskLevel.HIGH] == 25.0
    assert m.miles_by_level[RiskLevel.SEVERE] == 25.0
    assert m.unknown_miles == 25.0
    total = sum(m.miles_by_level.values()) + m.unknown_miles
    assert abs(total - route.distance_mi) <= 0.1
    assert m.max_level == RiskLevel.SEVERE
    assert m.worst_checkpoint_index == 3
    # Weighted avg on known 75 mi: (0*25 + 2*25 + 3*25) / 75 = 125/75 = 1.6667
    assert abs(m.avg_risk - (125.0 / 75.0)) < 0.01
