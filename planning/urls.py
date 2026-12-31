from django.urls import path

from . import views

app_name = "planning"

urlpatterns = [
    path("", views.today, name="today"),
    path("calendar/", views.calendar, name="calendar"),
    path("calendar/month/", views.calendar_month, name="calendar-month"),
    path("plan/", views.program_detail, name="plan"),
    path("plan/new/", views.program_new, name="program-new"),
    path("plan/reusable/", views.reusable_list, name="reusable-list"),
    path("plan/<int:pk>/", views.program_detail, name="program-detail"),
    path("plan/<int:pk>/edit/", views.program_edit, name="program-edit"),
    path("plan/<int:pk>/repeat/", views.program_repeat, name="program-repeat"),
    path("plan/<int:pk>/delete/", views.program_delete, name="program-delete"),
    path("plan/<int:program_pk>/mesocycles/new/", views.mesocycle_new, name="mesocycle-new"),
    path("plan/mesocycles/<int:pk>/edit/", views.mesocycle_edit, name="mesocycle-edit"),
    path("plan/mesocycles/<int:pk>/repeat/", views.mesocycle_repeat, name="mesocycle-repeat"),
    path("plan/mesocycles/<int:pk>/delete/", views.mesocycle_delete, name="mesocycle-delete"),
    path("plan/weeks/<int:pk>/", views.week_detail, name="week-detail"),
    path("plan/weeks/<int:pk>/edit/", views.week_edit, name="week-edit"),
    path("plan/weeks/<int:pk>/add-after/", views.week_add_after, name="week-add-after"),
    path("plan/weeks/<int:pk>/remove/", views.week_remove, name="week-remove"),
    path("plan/weeks/<int:pk>/fill/", views.week_fill, name="week-fill"),
    path("plan/weeks/<int:week_pk>/sessions/new/", views.session_new, name="session-new"),
    path("plan/weeks/<int:week_pk>/sessions/reusable/", views.session_use, name="session-use"),
    path("sessions/new/", views.session_add, name="session-add"),
    path("sessions/<int:pk>/edit/", views.session_edit, name="session-edit"),
    path("sessions/<int:pk>/details/", views.session_details, name="session-details"),
    path("sessions/<int:pk>/move/", views.session_move, name="session-move"),
    path("sessions/<int:pk>/skip/", views.session_skip, name="session-skip"),
    path("sessions/<int:pk>/skip/undo/", views.session_undo_skip, name="session-undo-skip"),
    path("sessions/<int:pk>/replace/", views.session_replace, name="session-replace"),
    path(
        "sessions/<int:pk>/replace/undo/", views.session_undo_replace, name="session-undo-replace"
    ),
    path("sessions/<int:pk>/duplicate/", views.session_duplicate, name="session-duplicate"),
    path("sessions/<int:pk>/reusable/", views.session_save_reusable, name="session-save-reusable"),
    path("sessions/<int:pk>/delete/", views.session_delete, name="session-delete"),
    path("sessions/<int:session_pk>/sections/new/", views.section_new, name="section-new"),
    path("sessions/sections/<int:pk>/edit/", views.section_edit, name="section-edit"),
    path("sessions/sections/<int:pk>/delete/", views.section_delete, name="section-delete"),
    path("sessions/sections/<int:pk>/move/", views.section_move, name="section-move"),
    path("sessions/sections/<int:pk>/exercises/", views.exercise_pick, name="exercise-pick"),
    path(
        "sessions/sections/<int:section_pk>/exercises/<int:exercise_pk>/",
        views.planned_new,
        name="planned-new",
    ),
    path("sessions/exercises/<int:pk>/edit/", views.planned_edit, name="planned-edit"),
    path("sessions/exercises/<int:pk>/delete/", views.planned_delete, name="planned-delete"),
    path("sessions/exercises/<int:pk>/move/", views.planned_move, name="planned-move"),
]
