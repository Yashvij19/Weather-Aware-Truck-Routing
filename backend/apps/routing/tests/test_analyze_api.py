from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_endpoint() -> None:
    client = APIClient()
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.django_db
def test_geocode_endpoint(settings: object) -> None:
    settings.FAKE_PROVIDERS = True  # type: ignore[attr-defined]
    client = APIClient()
    resp = client.get("/api/geocode", {"q": "Chicago"})
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert len(results) >= 1
    assert "Chicago" in results[0]["label"]


@pytest.mark.django_db
def test_analyze_endpoint_end_to_end(settings: object) -> None:
    settings.FAKE_PROVIDERS = True  # type: ignore[attr-defined]
    client = APIClient()
    depart = (datetime.now(UTC) + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    payload = {
        "origin": {"label": "Chicago, IL", "lat": 41.8781, "lon": -87.6298},
        "destination": {"label": "Denver, CO", "lat": 39.7392, "lon": -104.9903},
        "departure_time": depart.isoformat(),
        "load_weight_lb": 42000,
        "checkpoint_interval_mi": "auto",
    }
    resp = client.post("/api/analyze", payload, format="json")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["routes"]) == 3
    assert data["recommendation"]["recommended_route_id"] in {r["id"] for r in data["routes"]}
    assert data["heatmap"]["hours"] == 49
    assert len(data["heatmap"]["risk"]) == len(data["heatmap"]["points"])
    for row in data["heatmap"]["risk"]:
        assert len(row) == 49

    # Stored analysis can be retrieved by id
    detail = client.get(f"/api/analyses/{data['analysis_id']}")
    assert detail.status_code == 200
    assert detail.json()["analysis_id"] == data["analysis_id"]


@pytest.mark.django_db
def test_analyze_validation_error() -> None:
    client = APIClient()
    resp = client.post(
        "/api/analyze",
        {
            "origin": {"label": "A", "lat": 41.8781, "lon": -87.6298},
            "destination": {"label": "B", "lat": 41.8781, "lon": -87.6298},
            "departure_time": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
            "load_weight_lb": 90000,
        },
        format="json",
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "validation_error"
