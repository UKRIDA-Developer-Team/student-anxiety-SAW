from django.urls import path

from .views import (
    AnalysisRunDetailView,
    AnalysisRunResultsView,
    AssessmentResultView,
    PublicAssessmentResultView,
)

app_name = "analysis-api"

urlpatterns = [
    path("analysis/runs/<uuid:run_id>/", AnalysisRunDetailView.as_view(), name="run-detail"),
    path(
        "analysis/runs/<uuid:run_id>/results/",
        AnalysisRunResultsView.as_view(),
        name="run-results",
    ),
    path("results/public/<uuid:run_id>/", PublicAssessmentResultView.as_view(), name="public-result"),
    path("assess/", AssessmentResultView.as_view(), name="assess"),
    path("assessment/", AssessmentResultView.as_view(), name="assessment"),
]