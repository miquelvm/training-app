from django.contrib import admin

from .models import Exercise, StyleTag


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ["name", "kind", "category", "per_hand", "is_archived"]
    list_filter = ["kind", "category", "per_hand", "is_archived"]
    search_fields = ["name", "notes"]


@admin.register(StyleTag)
class StyleTagAdmin(admin.ModelAdmin):
    search_fields = ["name"]
