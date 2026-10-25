from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("assessment/", views.assessment, name="assessment"),
    path("result/", views.result, name="result"),
    path("result/<uuid:run_id>/", views.result, name="result_detail"),
    path("about/", views.about, name="about"),
    path("feedback/", views.feedback, name="feedback"),
]
