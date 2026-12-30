from django.contrib import admin
from django.db import connection
from django.http import HttpResponse
from django.contrib.auth import views as auth
from django.urls import path
from dashboard import views
from matching import views as matching

def healthz(request):
    connection.ensure_connection()
    return HttpResponse("ok")

urlpatterns = [
    path("healthz", healthz),
    path("", views.home, name="dashboard"),
    path("jobs/", views.jobs, name="jobs"),
    path("companies/", views.companies, name="companies"),
    path("companies/<int:pk>/", views.company, name="company"),
    path("companies/<int:pk>/action/", views.company_action, name="company_action"),
    path("activity/", views.activity, name="activity"),
    path("profile/", matching.profile, name="profile"),
    path("matches/", matching.matches, name="matches"),
    path("login/", auth.LoginView.as_view(), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
