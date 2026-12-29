from django.urls import path

from . import views

app_name = "library"

urlpatterns = [
    path("exercises/", views.exercise_list, name="exercise-list"),
    path("exercises/archived/", views.exercise_list, {"archived": True}, name="exercise-archived"),
    path("exercises/new/", views.exercise_edit, name="exercise-new"),
    path("exercises/<int:pk>/", views.exercise_edit, name="exercise-edit"),
    path(
        "exercises/<int:pk>/archive/",
        views.exercise_set_archived,
        {"archived": True},
        name="exercise-archive",
    ),
    path(
        "exercises/<int:pk>/restore/",
        views.exercise_set_archived,
        {"archived": False},
        name="exercise-restore",
    ),
    path("exercises/<int:pk>/delete/", views.exercise_delete, name="exercise-delete"),
]
