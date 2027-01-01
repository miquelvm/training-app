from django.contrib import admin

from .models import Test, TestResult


@admin.register(Test)
class TestAdmin(admin.ModelAdmin):
    list_display = ["name", "unit", "grip", "per_hand", "percent_of", "is_archived"]
    list_filter = ["is_archived", "per_hand", "grip"]
    list_select_related = ["percent_of"]
    search_fields = ["name", "protocol"]
    autocomplete_fields = ["percent_of"]


@admin.register(TestResult)
class TestResultAdmin(admin.ModelAdmin):
    list_display = ["test", "date", "side", "value", "bodyweight_kg"]
    list_filter = ["test", "side"]
    list_select_related = ["test"]
    search_fields = ["test__name", "notes"]
    date_hierarchy = "date"
    ordering = ["-date", "test", "side"]
    autocomplete_fields = ["test"]
