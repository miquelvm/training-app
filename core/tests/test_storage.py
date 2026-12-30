import os
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase, override_settings

from core.storage import DevelopmentStaticFilesStorage


class DevelopmentStorageTests(SimpleTestCase):
    def test_url_changes_with_the_file(self):
        with TemporaryDirectory() as folder, override_settings(STATICFILES_DIRS=[folder]):
            path = Path(folder, "test.css")
            path.write_text("a {}")
            os.utime(path, (1, 1))
            before = DevelopmentStaticFilesStorage().url("test.css")
            os.utime(path, (2, 2))
            self.assertNotEqual(DevelopmentStaticFilesStorage().url("test.css"), before)

    def test_other_files_keep_their_url(self):
        self.assertNotIn("?", DevelopmentStaticFilesStorage().url("icons.svg"))
