from django.urls import path

from .views import AnalysisRunCreateView, AnalysisRunResultsView

app_name = "analysis"

urlpatterns = [
    path("analysis/run/", AnalysisRunCreateView.as_view(), name="run"),
    path(
        "analysis/runs/<int:run_id>/results/",
        AnalysisRunResultsView.as_view(),
        name="run-results",
    ),
]
