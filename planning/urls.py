from django.urls import path

from . import views

app_name = "planning"

urlpatterns = [
    path("", views.today, name="today"),
    path("calendar/", views.calendar, name="calendar"),
    path("plan/", views.plan, name="plan"),
]
