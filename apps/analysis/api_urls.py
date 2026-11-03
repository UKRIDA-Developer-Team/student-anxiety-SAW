from django.urls import path

from .views import (
    AnalysisRunDetailView,
    AnalysisRunResultsView,
    AssessmentResultView,
    PublicAssessmentResultView,
)
from apps.analysis import api_mining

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
    # Mining endpoints
    path("mining/datasets/", api_mining.MiningDatasetListCreateView.as_view(), name="mining-datasets"),
    path("mining/datasets/<uuid:dataset_id>/", api_mining.MiningDatasetDetailView.as_view(), name="mining-dataset-detail"),
    path("mining/datasets/<uuid:dataset_id>/train/", api_mining.MiningDatasetTrainView.as_view(), name="mining-dataset-train"),
    path("mining/parameters/<uuid:param_id>/", api_mining.MiningParameterDetailView.as_view(), name="mining-parameter-detail"),
    path("mining/parameters/<uuid:param_id>/expert-weights/", api_mining.MiningParameterExpertWeightsView.as_view(), name="mining-parameter-expert-weights"),
    path("mining/parameters/<uuid:param_id>/activate/", api_mining.MiningParameterActivateView.as_view(), name="mining-parameter-activate"),
]