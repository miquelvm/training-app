from pathlib import Path

from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import StaticFilesStorage


class DevelopmentStaticFilesStorage(StaticFilesStorage):
    """Changes the URL of a stylesheet or script with the file, so browsers never use an old one."""

    def url(self, name):
        url = super().url(name)
        path = name.endswith((".css", ".js")) and finders.find(name)
        return f"{url}?v={Path(path).stat().st_mtime_ns}" if path else url
