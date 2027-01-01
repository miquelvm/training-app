from django.contrib import admin

from .models import ClimbAttempt, ClimbTally, ExerciseLog, NamedClimb, SessionLog, SetLog

# Logs share names, so they are picked from a list with dates (raw_id_fields).


class ExerciseLogInline(admin.TabularInline):
    model = ExerciseLog
    fields = ["position", "exercise", "done", "grip", "edge_mm", "notes"]
    autocomplete_fields = ["exercise"]
    extra = 0
    show_change_link = True


class ClimbAttemptInline(admin.TabularInline):
    model = ClimbAttempt
    autocomplete_fields = ["named_climb"]
    extra = 0


class SetLogInline(admin.TabularInline):
    model = SetLog
    extra = 0


class ClimbTallyInline(admin.TabularInline):
    model = ClimbTally
    extra = 0


@admin.register(SessionLog)
class SessionLogAdmin(admin.ModelAdmin):
    list_display = ["session", "session__date", "outcome", "readiness", "rpe", "completed_at"]
    list_filter = ["outcome", ("completed_at", admin.EmptyFieldListFilter)]
    list_select_related = ["session"]
    search_fields = ["session__title", "notes", "injury_area"]
    date_hierarchy = "session__date"
    ordering = ["-session__date", "session__position"]
    raw_id_fields = ["session"]
    inlines = [ExerciseLogInline, ClimbAttemptInline]


@admin.register(ExerciseLog)
class ExerciseLogAdmin(admin.ModelAdmin):
    list_display = [
        "exercise",
        "session_log__session",
        "session_log__session__date",
        "position",
        "done",
    ]
    list_filter = ["done", "exercise__kind"]
    list_select_related = ["exercise", "session_log__session"]
    search_fields = ["exercise__name", "session_log__session__title", "notes"]
    date_hierarchy = "session_log__session__date"
    ordering = ["-session_log__session__date", "session_log", "position"]
    raw_id_fields = ["session_log", "planned_exercise"]
    autocomplete_fields = ["exercise"]
    filter_horizontal = ["styles"]
    inlines = [SetLogInline, ClimbTallyInline]


@admin.register(SetLog)
class SetLogAdmin(admin.ModelAdmin):
    list_display = [
        "exercise_log",
        "exercise_log__session_log__session__date",
        "number",
        "side",
        "reps",
        "seconds",
        "load_kg",
        "rpe",
    ]
    list_filter = ["side"]
    list_select_related = ["exercise_log__exercise", "exercise_log__session_log__session"]
    search_fields = ["exercise_log__exercise__name"]
    ordering = ["-exercise_log__session_log__session__date", "exercise_log", "number", "side"]
    raw_id_fields = ["exercise_log"]


@admin.register(ClimbTally)
class ClimbTallyAdmin(admin.ModelAdmin):
    list_display = [
        "__str__",
        "exercise_log",
        "exercise_log__session_log__session__date",
        "flashes",
        "sends",
        "failed_tries",
    ]
    list_filter = ["grade"]
    list_select_related = ["exercise_log__exercise", "exercise_log__session_log__session"]
    search_fields = ["exercise_log__exercise__name"]
    ordering = ["-exercise_log__session_log__session__date", "exercise_log", "grade"]
    raw_id_fields = ["exercise_log"]


@admin.register(NamedClimb)
class NamedClimbAdmin(admin.ModelAdmin):
    list_display = ["name", "kind", "grade", "place"]
    list_filter = ["kind", "grade"]
    search_fields = ["name", "place", "notes"]


@admin.register(ClimbAttempt)
class ClimbAttemptAdmin(admin.ModelAdmin):
    list_display = ["named_climb", "session_log__session__date", "tries", "sent"]
    list_filter = ["sent"]
    list_select_related = ["named_climb", "session_log__session"]
    search_fields = ["named_climb__name"]
    ordering = ["-session_log__session__date", "pk"]
    raw_id_fields = ["session_log"]
    autocomplete_fields = ["named_climb"]
