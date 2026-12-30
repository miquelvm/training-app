from django.urls import path, register_converter

from . import views

app_name = "logbook"


class EntryKeyConverter:
    """An exercise in a log: see `find_entry`."""

    regex = "[pe][0-9]{1,18}"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return value


register_converter(EntryKeyConverter, "entry")

urlpatterns = [
    path("sessions/<int:pk>/", views.session_detail, name="session-detail"),
    path("sessions/<int:pk>/log/", views.session_log, name="session-log"),
    path("sessions/<int:pk>/log/save/", views.log_save, name="log-save"),
    path("sessions/<int:pk>/log/as-planned/", views.log_as_planned, name="log-as-planned"),
    path("sessions/<int:pk>/log/reopen/", views.log_reopen, name="log-reopen"),
    path("sessions/<int:pk>/log/delete/", views.log_delete, name="log-delete"),
    path("sessions/<int:pk>/log/exercises/", views.exercise_add, name="exercise-add"),
    path("sessions/<int:pk>/log/climbs/", views.climb_add, name="climb-add"),
    path("sessions/<int:pk>/log/climbs/new/", views.climb_add_new, name="climb-add-new"),
    path("sessions/<int:pk>/log/climbs/<int:attempt_pk>/", views.attempt_save, name="attempt-save"),
    path(
        "sessions/<int:pk>/log/climbs/<int:attempt_pk>/remove/",
        views.attempt_remove,
        name="attempt-remove",
    ),
    path("sessions/<int:pk>/log/<entry:key>/done/", views.entry_done, name="entry-done"),
    path("sessions/<int:pk>/log/<entry:key>/sets/", views.entry_sets, name="entry-sets"),
    path("sessions/<int:pk>/log/<entry:key>/sets/add/", views.set_add, name="set-add"),
    path("sessions/<int:pk>/log/<entry:key>/sets/remove/", views.set_remove, name="set-remove"),
    path("sessions/<int:pk>/log/<entry:key>/tally/", views.entry_tally, name="entry-tally"),
    path("sessions/<int:pk>/log/<entry:key>/grades/", views.grade_add, name="grade-add"),
    path("sessions/<int:pk>/log/<entry:key>/details/", views.entry_details, name="entry-details"),
    path("sessions/<int:pk>/log/<entry:key>/remove/", views.entry_remove, name="entry-remove"),
    path("climbs/", views.climb_list, name="climb-list"),
    path("climbs/new/", views.climb_new, name="climb-new"),
    path("climbs/<int:pk>/", views.climb_detail, name="climb-detail"),
    path("climbs/<int:pk>/edit/", views.climb_edit, name="climb-edit"),
    path("climbs/<int:pk>/delete/", views.climb_delete, name="climb-delete"),
]
