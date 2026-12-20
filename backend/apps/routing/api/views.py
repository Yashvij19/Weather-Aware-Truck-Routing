from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from django.db import DatabaseError
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.routing.api.serializers import AnalyzeRequestSerializer
from apps.routing.models import Analysis
from apps.routing.providers.base import ProviderError
from apps.routing.services.analyze import analyze_trip, get_providers

logger = logging.getLogger(__name__)


def _error_response(
    code: str,
    message: str,
    http_status: int,
    details: dict[str, Any] | None = None,
) -> Response:
    return Response(
        {"error": {"code": code, "message": message, "details": details or {}}},
        status=http_status,
    )


class HealthView(APIView):
    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class GeocodeView(APIView):
    throttle_scope = "geocode"

    def get(self, request: Request) -> Response:
        query = str(request.query_params.get("q", "")).strip()
        if len(query) < 2:
            return Response({"results": []})
        _, geocoding_provider, _, _ = get_providers()
        try:
            places = geocoding_provider.search(query=query, limit=5)
        except ProviderError as exc:
            return _error_response(exc.code, exc.message, exc.status_code)
        return Response(
            {
                "results": [
                    {"id": p.id, "label": p.label, "lat": p.lat, "lon": p.lon} for p in places
                ]
            }
        )


class AnalyzeView(APIView):
    throttle_scope = "analyze"

    def post(self, request: Request) -> Response:
        serializer = AnalyzeRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(
                "validation_error",
                "Invalid trip analysis request.",
                status.HTTP_400_BAD_REQUEST,
                details=serializer.errors,
            )

        try:
            result = analyze_trip(serializer.validated_data)
        except ProviderError as exc:
            return _error_response(exc.code, exc.message, exc.status_code)
        except Exception:
            logger.exception("Unexpected error during trip analysis")
            return _error_response(
                "internal_error",
                "An unexpected error occurred while analyzing routes.",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        if not result:
            return _error_response(
                "no_route_found",
                "No route found between origin and destination.",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        try:
            Analysis.objects.create(
                id=UUID(result["analysis_id"]),
                request=result["input"],
                response=result,
            )
        except (DatabaseError, ValueError):
            logger.warning("Skipping analysis persistence (DB table unavailable or invalid UUID)")

        return Response(result, status=status.HTTP_200_OK)


class AnalysisDetailView(APIView):
    def get(self, request: Request, analysis_id: UUID) -> Response:
        try:
            record = Analysis.objects.filter(id=analysis_id).first()
        except DatabaseError:
            record = None
        if record is None:
            return _error_response(
                "not_found",
                "Analysis not found.",
                status.HTTP_404_NOT_FOUND,
            )
        return Response(record.response)
