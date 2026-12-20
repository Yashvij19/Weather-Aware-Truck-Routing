from __future__ import annotations

from apps.routing.domain.types import RiskAssessment, RiskLevel, WeatherSample

# Data-table thresholds evaluated from highest level downward (Section 8.1).
# Tuple shape: (threshold, level, operator)
THRESHOLDS: dict[str, list[tuple[float, RiskLevel, str]]] = {
    "wind": [
        (25.0, RiskLevel.MODERATE, ">="),
        (35.0, RiskLevel.HIGH, ">="),
        (45.0, RiskLevel.SEVERE, ">="),
        (55.0, RiskLevel.NO_TRAVEL, ">="),
    ],
    "rain": [
        (0.10, RiskLevel.MODERATE, ">="),
        (0.25, RiskLevel.HIGH, ">="),
        (0.50, RiskLevel.SEVERE, ">="),
        (1.00, RiskLevel.NO_TRAVEL, ">"),
    ],
    "snow": [
        (0.5, RiskLevel.MODERATE, ">="),
        (1.0, RiskLevel.HIGH, ">="),
        (2.0, RiskLevel.SEVERE, ">="),
        (3.0, RiskLevel.NO_TRAVEL, ">"),
    ],
}

_DISPLAY_LEVEL = {
    RiskLevel.LOW: "Low",
    RiskLevel.MODERATE: "Moderate",
    RiskLevel.HIGH: "High",
    RiskLevel.SEVERE: "Severe",
    RiskLevel.NO_TRAVEL: "No Travel",
}


def classify_metric(metric: str, value: float) -> RiskLevel:
    """Classify a single weather metric using THRESHOLDS from highest level down."""
    rules = THRESHOLDS[metric]
    for threshold, level, op in reversed(rules):
        if op == ">=" and value >= threshold:
            return level
        if op == ">" and value > threshold:
            return level
    return RiskLevel.LOW


def assess(
    weather: WeatherSample,
    load_lb: int,
    wind_metric: str = "sustained",
) -> RiskAssessment:
    """Assess overall checkpoint risk using base thresholds and truck load rules."""
    raw_wind = weather.gust_mph if wind_metric == "gust" else weather.wind_mph
    wind = round(raw_wind, 1)
    rain = round(weather.rain_in_hr, 2)
    snow = round(weather.snow_in_hr, 2)

    wind_level = classify_metric("wind", wind)
    rain_level = classify_metric("rain", rain)
    snow_level = classify_metric("snow", snow)

    level = max(wind_level, rain_level, snow_level)
    drivers: list[str] = []

    wind_label = "Gust" if wind_metric == "gust" else "Wind"
    if wind_level > RiskLevel.LOW:
        drivers.append(f"{wind_label} {wind:.1f} mph ({_DISPLAY_LEVEL[wind_level]})")
    if rain_level > RiskLevel.LOW:
        drivers.append(f"Rain {rain:.2f} in/hr ({_DISPLAY_LEVEL[rain_level]})")
    if snow_level > RiskLevel.LOW:
        drivers.append(f"Snow {snow:.2f} in/hr ({_DISPLAY_LEVEL[snow_level]})")

    # Load rules (Section 8.2) — can only raise risk level.
    if wind >= 55.0:
        level = max(level, RiskLevel.NO_TRAVEL)
        drivers.append(f"{wind_label} {wind:.1f} mph reaches 55 mph No Travel limit for all loads")
    elif 45.0 <= wind < 55.0 and load_lb > 30_000:
        level = max(level, RiskLevel.NO_TRAVEL)
        drivers.append(
            f"{wind_label} {wind:.1f} mph with {load_lb:,} lb load exceeds the "
            "30,000 lb limit at 45-54 mph: No Travel"
        )
    elif 35.0 <= wind < 45.0 and load_lb > 40_000:
        level = max(level, RiskLevel.SEVERE)
        drivers.append(
            f"{wind_label} {wind:.1f} mph with {load_lb:,} lb load exceeds the "
            "40,000 lb limit at 35-44 mph: raised to Severe"
        )

    return RiskAssessment(
        level=level,
        wind_level=wind_level,
        rain_level=rain_level,
        snow_level=snow_level,
        drivers=drivers,
    )
