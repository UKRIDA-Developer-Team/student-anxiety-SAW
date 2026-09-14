from django.urls import path

from .views import (
    AnalysisRunDetailView,
    AnalysisRunResultsView,
)

app_name = "analysis-api"

urlpatterns = [
    path("analysis/runs/<uuid:run_id>/", AnalysisRunDetailView.as_view(), name="run-detail"),
    path(
        "analysis/runs/<uuid:run_id>/results/",
        AnalysisRunResultsView.as_view(),
        name="run-results",
    ),
]