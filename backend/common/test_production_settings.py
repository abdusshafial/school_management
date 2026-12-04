import os
import runpy
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from config.settings import base


class ProductionSettingsTests(SimpleTestCase):
    def test_hsts_accepts_zero_and_rejects_invalid_environment_values(self):
        with patch.multiple(
            base,
            SECRET_KEY="settings-test-secret",
            ALLOWED_HOSTS=["school.example.com"],
            DATABASES={"default": {"PASSWORD": "settings-test-password"}},
        ):
            with patch.dict(os.environ, {"DJANGO_HSTS_SECONDS": "0"}):
                settings = runpy.run_module("config.settings.production")
            self.assertEqual(settings["SECURE_HSTS_SECONDS"], 0)

            for value in ("-1", "forever"):
                with self.subTest(value=value):
                    with patch.dict(os.environ, {"DJANGO_HSTS_SECONDS": value}):
                        with self.assertRaisesMessage(ImproperlyConfigured, "nonnegative integer"):
                            runpy.run_module("config.settings.production")
