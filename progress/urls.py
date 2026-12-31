from django.urls import path

from . import views

app_name = "progress"

urlpatterns = [
    path("progress/", views.index, name="index"),
    path("progress/tests/", views.test_progress, name="test-progress"),
    path("progress/tests/<int:pk>/", views.test_detail, name="test-detail"),
    path("progress/tests/<int:pk>/new/", views.result_edit, name="result-new"),
    path("progress/tests/<int:pk>/<str:day>/", views.result_edit, name="result-edit"),
    path("progress/tests/<int:pk>/<str:day>/delete/", views.result_delete, name="result-delete"),
    path("progress/test-day/<str:day>/", views.test_day, name="test-day"),
    path("progress/grades/", views.grades_week, name="grades-week"),
    path("progress/grades/mesocycle/", views.grades_mesocycle, name="grades-mesocycle"),
    path("progress/grades/mesocycle/<int:pk>/", views.grades_mesocycle, name="grades-mesocycle"),
    path("progress/trends/", views.trends, name="trends"),
    path("progress/trends/<int:pk>/", views.trends, name="trends"),
    path("progress/load/", views.load_list, name="load-list"),
    path("progress/load/<int:pk>/", views.load_detail, name="load-detail"),
    path("progress/load/<int:pk>/<slug:grip>/", views.load_detail, name="load-detail"),
    path("progress/sessions/", views.session_counts, name="session-counts"),
    path("progress/sessions/<int:pk>/", views.session_counts, name="session-counts"),
    path("progress/notes/", views.notes, name="notes"),
    path("tests/", views.test_list, name="test-list"),
    path("tests/archived/", views.test_list, {"archived": True}, name="test-archived"),
    path("tests/new/", views.test_edit, name="test-new"),
    path("tests/<int:pk>/", views.test_edit, name="test-edit"),
    path(
        "tests/<int:pk>/archive/", views.test_set_archived, {"archived": True}, name="test-archive"
    ),
    path(
        "tests/<int:pk>/restore/", views.test_set_archived, {"archived": False}, name="test-restore"
    ),
    path("tests/<int:pk>/delete/", views.test_delete, name="test-delete"),
]
