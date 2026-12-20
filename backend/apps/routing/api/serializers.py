from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from rest_framework import serializers

from apps.routing.domain.geometry import haversine_mi


class LocationInputSerializer(serializers.Serializer[dict[str, Any]]):
    label = serializers.CharField(max_length=256, required=False, allow_blank=True, default="")
    lat = serializers.FloatField(min_value=-90.0, max_value=90.0)
    lon = serializers.FloatField(min_value=-180.0, max_value=180.0)


class AnalyzeRequestSerializer(serializers.Serializer[dict[str, Any]]):
    origin = LocationInputSerializer()
    destination = LocationInputSerializer()
    departure_time = serializers.DateTimeField()
    load_weight_lb = serializers.IntegerField(min_value=1, max_value=80_000)
    checkpoint_interval_mi = serializers.CharField(default="auto")

    def validate_checkpoint_interval_mi(self, value: Any) -> str | int:
        raw = str(value).strip().lower()
        if raw == "auto":
            return "auto"
        if raw in ("10", "25", "50"):
            return int(raw)
        raise serializers.ValidationError("Must be one of: auto, 10, 25, 50.")

    def validate_departure_time(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        now = datetime.now(UTC)
        if value < now - timedelta(minutes=5):
            raise serializers.ValidationError("Departure time cannot be in the past.")
        if value > now + timedelta(days=7):
            raise serializers.ValidationError("Departure time must be within 7 days from now.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        origin = attrs["origin"]
        dest = attrs["destination"]
        dist = haversine_mi(origin["lat"], origin["lon"], dest["lat"], dest["lon"])
        if dist <= 1.0:
            raise serializers.ValidationError(
                "Origin and destination must be more than 1 mile apart."
            )
        return attrs
