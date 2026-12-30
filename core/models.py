from django.db import models


class AppState(models.Model):
    """A single row, created by the first download."""

    last_download_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name="app_state_one_row")]

    def __str__(self):
        return "App state"
