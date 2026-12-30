from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import LoginForm

app_name = "core"

urlpatterns = [
    path(
        "login/",
        LoginView.as_view(
            template_name="core/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("more/", views.more, name="more"),
    path("settings/", views.settings, name="settings"),
    path("settings/download/", views.download, name="download"),
]
