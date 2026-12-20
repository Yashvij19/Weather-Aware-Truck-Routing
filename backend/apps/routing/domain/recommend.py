from __future__ import annotations

from apps.routing.domain.types import Recommendation, RiskLevel, ScoredRoute

# (metric_name, extractor, tolerance)
_RANK_CRITERIA = [
    ("no_travel", lambda sr: sr.metrics.miles_by_level[RiskLevel.NO_TRAVEL], 0.5),
    ("severe", lambda sr: sr.metrics.miles_by_level[RiskLevel.SEVERE], 1.0),
    ("high", lambda sr: sr.metrics.miles_by_level[RiskLevel.HIGH], 1.0),
    ("avg_risk", lambda sr: sr.metrics.avg_risk, 0.02),
    ("duration", lambda sr: sr.metrics.duration_s, 300.0),
    ("distance", lambda sr: sr.metrics.distance_mi, 0.0),
]


def _is_better(a: ScoredRoute, b: ScoredRoute) -> tuple[bool, str]:
    """Return (True, criterion) if route `a` beats route `b`, else (False, criterion)."""
    for name, fn, tol in _RANK_CRITERIA:
        va = fn(a)
        vb = fn(b)
        diff = va - vb
        if abs(diff) > tol:
            return diff < 0, name
    return False, "tie"


def _build_reason(
    best: ScoredRoute,
    runner_up: ScoredRoute | None,
    fastest: ScoredRoute,
    deciding_criterion: str,
) -> str:
    best_name = best.route.id.replace("route-", "Route ")
    if runner_up is None:
        return f"{best_name} is the only available route option."

    ru_name = runner_up.route.id.replace("route-", "Route ")
    extra_min = round((best.metrics.duration_s - fastest.metrics.duration_s) / 60.0)
    time_clause = ""
    if best.route.id != fastest.route.id and extra_min > 0:
        time_clause = f", adding {extra_min} min vs fastest"

    if deciding_criterion == "no_travel":
        b_nt = best.metrics.miles_by_level[RiskLevel.NO_TRAVEL]
        r_nt = runner_up.metrics.miles_by_level[RiskLevel.NO_TRAVEL]
        return (
            f"{best_name} has {b_nt:.0f} No Travel miles vs "
            f"{r_nt:.0f} on {ru_name}{time_clause}."
        )
    if deciding_criterion == "severe":
        b_s = best.metrics.miles_by_level[RiskLevel.SEVERE]
        r_s = runner_up.metrics.miles_by_level[RiskLevel.SEVERE]
        return f"{best_name} has {b_s:.0f} Severe miles vs {r_s:.0f} on {ru_name}{time_clause}."
    if deciding_criterion == "high":
        b_h = best.metrics.miles_by_level[RiskLevel.HIGH]
        r_h = runner_up.metrics.miles_by_level[RiskLevel.HIGH]
        return f"{best_name} has {b_h:.0f} High miles vs {r_h:.0f} on {ru_name}{time_clause}."
    if deciding_criterion == "avg_risk":
        return (
            f"{best_name} has lower average risk ({best.metrics.avg_risk:.2f} vs "
            f"{runner_up.metrics.avg_risk:.2f} on {ru_name}){time_clause}."
        )
    if deciding_criterion == "duration":
        saved_min = round((runner_up.metrics.duration_s - best.metrics.duration_s) / 60.0)
        return f"{best_name} matches safety risk and is {saved_min} min faster than {ru_name}."
    if deciding_criterion == "distance":
        return (
            f"{best_name} matches safety and duration and is shorter "
            f"({best.metrics.distance_mi:.1f} vs {runner_up.metrics.distance_mi:.1f} mi)."
        )
    return f"{best_name} is recommended based on overall risk and travel time."


def recommend_routes(scored_routes: list[ScoredRoute]) -> Recommendation:
    """Rank up to 3 routes via single-pass tournament and assign labels (Section 9)."""
    if not scored_routes:
        raise ValueError("At least one scored route is required")

    remaining = list(scored_routes)
    ranking: list[ScoredRoute] = []
    while remaining:
        best = remaining[0]
        for candidate in remaining[1:]:
            better, _ = _is_better(candidate, best)
            if better:
                best = candidate
        ranking.append(best)
        remaining.remove(best)

    recommended = ranking[0]
    runner_up = ranking[1] if len(ranking) > 1 else None

    fastest = min(scored_routes, key=lambda sr: sr.metrics.duration_s)
    safest = min(
        scored_routes,
        key=lambda sr: (
            sr.metrics.miles_by_level[RiskLevel.NO_TRAVEL],
            sr.metrics.miles_by_level[RiskLevel.SEVERE]
            + sr.metrics.miles_by_level[RiskLevel.HIGH],
            sr.metrics.avg_risk,
        ),
    )

    for sr in scored_routes:
        labels: list[str] = []
        if sr.route.id == recommended.route.id:
            labels.append("Recommended")
        if sr.route.id == fastest.route.id:
            labels.append("Fastest")
        if sr.route.id == safest.route.id:
            labels.append("Safest")
        sr.labels = labels

    deciding_criterion = "tie"
    if runner_up is not None:
        _, deciding_criterion = _is_better(recommended, runner_up)

    reason = _build_reason(recommended, runner_up, fastest, deciding_criterion)

    all_blocked = all(
        sr.metrics.miles_by_level[RiskLevel.NO_TRAVEL] > 0.0 for sr in scored_routes
    )
    warning = (
        "All routes cross No Travel conditions at the planned departure. "
        "Consider delaying departure."
        if all_blocked
        else None
    )

    extra_minutes = round((recommended.metrics.duration_s - fastest.metrics.duration_s) / 60.0)
    severe_avoided = round(
        fastest.metrics.miles_by_level[RiskLevel.SEVERE]
        - recommended.metrics.miles_by_level[RiskLevel.SEVERE],
        1,
    )
    no_travel_avoided = round(
        fastest.metrics.miles_by_level[RiskLevel.NO_TRAVEL]
        - recommended.metrics.miles_by_level[RiskLevel.NO_TRAVEL],
        1,
    )

    return Recommendation(
        recommended_route_id=recommended.route.id,
        ranking=[sr.route.id for sr in ranking],
        reason=reason,
        tradeoff={
            "vs_fastest_extra_minutes": extra_minutes,
            "severe_miles_avoided": severe_avoided,
            "no_travel_miles_avoided": no_travel_avoided,
        },
        all_blocked=all_blocked,
        warning=warning,
    )
