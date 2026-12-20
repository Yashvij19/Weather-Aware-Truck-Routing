from __future__ import annotations

from datetime import datetime, timedelta

from apps.routing.domain.types import Checkpoint, RiskLevel, Route, RouteMetrics


def compute_route_metrics(
    route: Route,
    checkpoints: list[Checkpoint],
    depart_at_utc: datetime,
    truck_duration_factor: float = 1.0,
) -> RouteMetrics:
    """Compute stretch-owned miles per risk level, avg risk, and arrival time (Section 8.4)."""
    miles_by_level: dict[RiskLevel, float] = {level: 0.0 for level in RiskLevel}
    unknown_miles = 0.0
    weighted_risk = 0.0
    known_miles = 0.0
    max_level: RiskLevel | None = None
    worst_idx: int | None = None

    total = route.distance_mi
    n = len(checkpoints)

    for i, cp in enumerate(checkpoints):
        if n == 1:
            start = 0.0
            end = total
        else:
            start = 0.0 if i == 0 else (checkpoints[i - 1].distance_mi + cp.distance_mi) / 2.0
            end = total if i == n - 1 else (cp.distance_mi + checkpoints[i + 1].distance_mi) / 2.0
        start = max(0.0, min(total, start))
        end = max(0.0, min(total, end))
        stretch = max(0.0, end - start)

        if cp.assessment is None:
            unknown_miles += stretch
            continue

        lvl = cp.assessment.level
        miles_by_level[lvl] += stretch
        known_miles += stretch
        weighted_risk += float(lvl) * stretch

        if max_level is None or lvl > max_level:
            max_level = lvl
            worst_idx = cp.index

    effective_duration_s = route.duration_s * truck_duration_factor
    arrival_utc = (
        checkpoints[-1].eta_utc
        if checkpoints
        else depart_at_utc + timedelta(seconds=effective_duration_s)
    )
    avg_risk = round(weighted_risk / known_miles, 4) if known_miles > 0.0 else 0.0

    return RouteMetrics(
        distance_mi=round(total, 1),
        duration_s=round(effective_duration_s),
        departure_utc=depart_at_utc,
        arrival_utc=arrival_utc,
        miles_by_level={lvl: round(val, 1) for lvl, val in miles_by_level.items()},
        unknown_miles=round(unknown_miles, 1),
        avg_risk=avg_risk,
        max_level=max_level,
        worst_checkpoint_index=worst_idx,
    )
