import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BACKEND_DIR = Path(__file__).resolve().parent.parent


class SecretKeySettingsTests(SimpleTestCase):
    def load_settings(self, **env):
        return subprocess.run(
            [sys.executable, "-c", "import django; django.setup()"],
            cwd=BACKEND_DIR,
            env={**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings", **env},
            capture_output=True,
            text=True,
            timeout=60,
        )

    def test_production_settings_require_a_secret_key(self):
        result = self.load_settings(DJANGO_DEBUG="False", DJANGO_SECRET_KEY="")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", result.stderr)

    def test_debug_settings_fall_back_to_a_development_key(self):
        result = self.load_settings(DJANGO_DEBUG="True", DJANGO_SECRET_KEY="")

        self.assertEqual(result.returncode, 0, result.stderr)
