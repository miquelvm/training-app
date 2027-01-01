from django.contrib import admin

from .models import Mesocycle, PlannedExercise, Program, Section, Session, Week

# Weeks, sessions and sections share names, so they are picked from a list with
# dates (raw_id_fields) and not from a dropdown.


class MesocycleInline(admin.TabularInline):
    model = Mesocycle
    fields = ["position", "name", "focus"]
    extra = 0
    show_change_link = True


class WeekInline(admin.TabularInline):
    model = Week
    extra = 0
    show_change_link = True


class SessionInline(admin.TabularInline):
    model = Session
    fields = ["date", "position", "title", "kind", "is_high", "status"]
    extra = 0
    show_change_link = True


class SectionInline(admin.TabularInline):
    model = Section
    fields = ["position", "name", "rounds"]
    extra = 0
    show_change_link = True


class PlannedExerciseInline(admin.TabularInline):
    model = PlannedExercise
    fields = ["position", "exercise", "sets", "reps", "load_kg", "target_note"]
    autocomplete_fields = ["exercise"]
    extra = 0
    show_change_link = True


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ["name", "start_date", "goal"]
    search_fields = ["name", "goal", "notes"]
    inlines = [MesocycleInline]


@admin.register(Mesocycle)
class MesocycleAdmin(admin.ModelAdmin):
    list_display = ["name", "program", "position", "focus"]
    list_filter = ["program"]
    list_select_related = ["program"]
    search_fields = ["name", "focus", "notes"]
    ordering = ["-program__start_date", "position"]
    inlines = [WeekInline]


@admin.register(Week)
class WeekAdmin(admin.ModelAdmin):
    list_display = ["start_date", "mesocycle", "position", "label", "is_deload"]
    list_filter = ["mesocycle__program", "is_deload"]
    list_select_related = ["mesocycle"]
    search_fields = ["label", "mesocycle__name"]
    date_hierarchy = "start_date"
    ordering = ["-start_date"]
    raw_id_fields = ["mesocycle"]
    inlines = [SessionInline]


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ["title", "date", "position", "kind", "status", "is_high", "is_reusable"]
    list_filter = ["status", "kind", "is_high", "is_reusable"]
    search_fields = ["title", "notes"]
    date_hierarchy = "date"
    ordering = ["-date", "position"]
    raw_id_fields = ["week", "replaces"]
    inlines = [SectionInline]


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ["name", "session", "session__date", "position", "rounds"]
    list_select_related = ["session"]
    search_fields = ["name", "notes", "session__title"]
    ordering = ["-session__date", "session", "position"]
    raw_id_fields = ["session"]
    inlines = [PlannedExerciseInline]


@admin.register(PlannedExercise)
class PlannedExerciseAdmin(admin.ModelAdmin):
    list_display = [
        "exercise",
        "summary",
        "section",
        "section__session",
        "section__session__date",
        "position",
    ]
    list_filter = ["exercise__kind", "grip"]
    list_select_related = ["exercise", "section__session"]
    search_fields = ["exercise__name", "section__session__title", "target_note", "notes"]
    ordering = ["-section__session__date", "section", "position"]
    raw_id_fields = ["section"]
    autocomplete_fields = ["exercise"]
