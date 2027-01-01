from django.contrib import admin

from .models import AppState


@admin.register(AppState)
class AppStateAdmin(admin.ModelAdmin):
    list_display = ["__str__", "last_download_at"]

    def has_add_permission(self, request):
        """The first download creates the only row."""
        return False
