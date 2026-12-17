import os
import secrets
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class ProductionSettingsTests(SimpleTestCase):
    def run_settings_import(self, **overrides):
        environment = os.environ.copy()
        for name in ("APP_ENV", "DEBUG", "SECRET_KEY", "ALLOWED_HOSTS", "DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST"):
            environment.pop(name, None)
        environment.update(overrides)
        return subprocess.run(
            [sys.executable, "-c", "import config.settings"],
            cwd=PROJECT_ROOT,
            env=environment,
            capture_output=True,
            text=True,
        )

    def test_production_rejects_missing_secret_and_database_credentials(self):
        result = self.run_settings_import(
            APP_ENV="production",
            DEBUG="False",
            ALLOWED_HOSTS="events.example.com",
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY is required", result.stderr)

    def test_production_rejects_weak_repeated_secret(self):
        result = self.run_settings_import(
            APP_ENV="production",
            DEBUG="False",
            SECRET_KEY="A" * 64,
            ALLOWED_HOSTS="events.example.com",
            DB_NAME="eventplanet_prod",
            DB_USER="eventplanet_app",
            DB_PASSWORD="a-production-only-database-password",
            DB_HOST="db.internal.corp",
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("strong, non-placeholder", result.stderr)

    def test_production_accepts_explicit_secure_configuration(self):
        result = self.run_settings_import(
            APP_ENV="production",
            DEBUG="False",
            SECRET_KEY=secrets.token_urlsafe(50),
            ALLOWED_HOSTS="events.example.com",
            DB_NAME="eventplanet_prod",
            DB_USER="eventplanet_app",
            DB_PASSWORD="a-production-only-database-password",
            DB_HOST="db.internal.corp",
        )

        self.assertEqual(result.returncode, 0, result.stderr)
