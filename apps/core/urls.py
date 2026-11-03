from django.contrib.auth.views import LogoutView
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
    path("feedback/submit/", views.feedback_submit, name="feedback_submit"),

    # Portal admin
    path("portal/admin/", views.admin_login, name="admin_login"),
    path("portal/admin/dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path(
        "portal/admin/responses/<uuid:response_id>/",
        views.admin_response_detail,
        name="admin_response_detail",
    ),
    path("portal/admin/pertanyaan/", views.admin_questions, name="admin_questions"),
    path("portal/admin/data-mining/", views.admin_data_mining, name="admin_data_mining"),
    path("portal/admin/feedback/", views.admin_feedback, name="admin_feedback"),
    path(
        "portal/admin/logout/",
        LogoutView.as_view(next_page="core:admin_login"),
        name="admin_logout",
    ),

]