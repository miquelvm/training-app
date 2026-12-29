import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase


class ProductionSettingsTests(SimpleTestCase):
    def import_settings(self, **env):
        clean = {k: v for k, v in os.environ.items() if k not in {"DEBUG", "SECRET_KEY"}}
        return subprocess.run(
            [sys.executable, "-c", "import config.settings as s; print(s.DEBUG)"],
            cwd=settings.BASE_DIR,
            env=clean | env,
            capture_output=True,
            text=True,
        )

    def test_refuses_to_start_without_secret_key(self):
        result = self.import_settings()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Set SECRET_KEY", result.stderr)

    def test_debug_is_off_by_default(self):
        result = self.import_settings(SECRET_KEY="test")
        self.assertEqual(result.stdout.strip(), "False")
