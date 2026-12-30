from datetime import date

from django.utils import timezone

from .models import AppState

REMINDER_DAYS = 30


def last_download_on() -> date | None:
    downloaded_at = AppState.objects.values_list("last_download_at", flat=True).first()
    return downloaded_at and timezone.localtime(downloaded_at).date()


def download_reminder(today: date) -> str:
    """Empty when no download is due."""
    last = last_download_on()
    if not last:
        return "No download yet"
    days = (today - last).days
    return f"Last download {days} days ago" if days > REMINDER_DAYS else ""
