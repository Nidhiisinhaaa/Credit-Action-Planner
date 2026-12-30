from django.urls import path

from planner import views

urlpatterns = [
    path("api/profiles", views.profiles),
    path("api/plan", views.plan),
    path("api/explain", views.explain),
    path("healthz", views.healthz),
]
