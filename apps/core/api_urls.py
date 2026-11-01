from django.urls import path

from apps.core import api_views

app_name = "core-api"

urlpatterns = [
    path("questions/", api_views.QuestionListCreateView.as_view(), name="question-list"),
    path("questions/<slug:code>/", api_views.QuestionDetailView.as_view(), name="question-detail"),
    path("factors/<slug:factor_key>/", api_views.FactorSettingView.as_view(), name="factor-setting"),
]
