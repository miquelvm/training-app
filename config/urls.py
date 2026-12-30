from django.urls import include, path

urlpatterns = [
    path("", include("core.urls")),
    path("", include("library.urls")),
    path("", include("planning.urls")),
    path("", include("logbook.urls")),
    path("", include("progress.urls")),
]
