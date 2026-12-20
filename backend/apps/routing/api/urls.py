from django.urls import path

from apps.routing.api.views import AnalysisDetailView, AnalyzeView, GeocodeView, HealthView

urlpatterns = [
    path("health", HealthView.as_view(), name="health"),
    path("geocode", GeocodeView.as_view(), name="geocode"),
    path("analyze", AnalyzeView.as_view(), name="analyze"),
    path("analyses/<uuid:analysis_id>", AnalysisDetailView.as_view(), name="analysis-detail"),
]
