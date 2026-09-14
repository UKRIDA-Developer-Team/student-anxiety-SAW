from django.urls import path

from .views import (
    ProjectAlternativesView,
    ProjectCriteriaView,
    ProjectDetailView,
    ProjectListCreateView,
    ProjectValuesView,
)
from apps.analysis.views import AnalysisRunCreateView, ProjectAnalysisRunListView

app_name = "projects-api"

urlpatterns = [
    path("", ProjectListCreateView.as_view(), name="project-list"),
    path("<uuid:project_id>/", ProjectDetailView.as_view(), name="project-detail"),
    path("<uuid:project_id>/criteria/", ProjectCriteriaView.as_view(), name="project-criteria"),
    path("<uuid:project_id>/alternatives/", ProjectAlternativesView.as_view(), name="project-alternatives"),
    path("<uuid:project_id>/values/", ProjectValuesView.as_view(), name="project-values"),
    path("<uuid:project_id>/analysis/run/", AnalysisRunCreateView.as_view(), name="project-analysis-run"),
    path("<uuid:project_id>/analysis/runs/", ProjectAnalysisRunListView.as_view(), name="project-analysis-runs"),
]
