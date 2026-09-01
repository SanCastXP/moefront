"""Settings hardening tests (T4).

Covers env-driven SECRET_KEY/DEBUG/ALLOWED_HOSTS, restricted CORS and the
WhiteNoise storage backend. The env-driven settings are verified by reloading
the settings module with a patched environment; CORS enforcement is verified
over real HTTP requests through the corsheaders middleware.
"""

import importlib
import os
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings

import mf_backend.settings as settings_module

# Base env used for every reload so the module never depends on a real .env.
BASE_ENV = {
    "SECRET_KEY": "test-secret-key-0123456789",
    "ALLOWED_HOSTS": "localhost,127.0.0.1",
    "DEBUG": "False",
}


class EnvDrivenSettingsTest(SimpleTestCase):
    def tearDown(self):
        # patch.dict already restored os.environ; reload with it so the module
        # is left in a consistent state for the rest of the suite.
        importlib.reload(settings_module)

    @patch.dict(os.environ, {**BASE_ENV, "DEBUG": ""}, clear=True)
    def test_debug_defaults_to_false(self):
        importlib.reload(settings_module)
        self.assertIs(settings_module.DEBUG, False)

    @patch.dict(os.environ, {**BASE_ENV, "DEBUG": "true"}, clear=True)
    def test_debug_true_from_env(self):
        importlib.reload(settings_module)
        self.assertIs(settings_module.DEBUG, True)

    @patch.dict(os.environ, {"SECRET_KEY": ""}, clear=True)
    def test_empty_secret_key_raises_improperly_configured(self):
        with self.assertRaises(ImproperlyConfigured):
            importlib.reload(settings_module)

    @patch.dict(
        os.environ,
        {**BASE_ENV, "ALLOWED_HOSTS": " moefront.com ,  api.moefront.com ,localhost "},
        clear=True,
    )
    def test_allowed_hosts_split_and_stripped(self):
        importlib.reload(settings_module)
        self.assertEqual(
            settings_module.ALLOWED_HOSTS,
            ["moefront.com", "api.moefront.com", "localhost"],
        )

    @patch.dict(
        os.environ,
        {
            **BASE_ENV,
            "ALLOWED_HOSTS": "moefront.com,www.moefront.com,localhost,127.0.0.1",
        },
        clear=True,
    )
    def test_allowed_hosts_parses_prod_value_with_www(self):
        importlib.reload(settings_module)
        self.assertEqual(
            settings_module.ALLOWED_HOSTS,
            ["moefront.com", "www.moefront.com", "localhost", "127.0.0.1"],
        )
        self.assertNotIn("api.moefront.com", settings_module.ALLOWED_HOSTS)

    @patch.dict(os.environ, {**BASE_ENV, "DEBUG": "False"}, clear=True)
    def test_cors_prod_only_moefront(self):
        importlib.reload(settings_module)
        self.assertIs(settings_module.CORS_ALLOW_ALL_ORIGINS, False)
        self.assertEqual(settings_module.CORS_ALLOWED_ORIGINS, ["https://moefront.com"])

    @patch.dict(os.environ, {**BASE_ENV, "DEBUG": "True"}, clear=True)
    def test_cors_dev_localhost_origins(self):
        importlib.reload(settings_module)
        self.assertIs(settings_module.CORS_ALLOW_ALL_ORIGINS, False)
        self.assertIn("http://localhost:4321", settings_module.CORS_ALLOWED_ORIGINS)
        self.assertIn("http://127.0.0.1:5173", settings_module.CORS_ALLOWED_ORIGINS)
        self.assertNotIn("https://moefront.com", settings_module.CORS_ALLOWED_ORIGINS)


class CorsEnforcementTest(TestCase):
    @override_settings(
        CORS_ALLOW_ALL_ORIGINS=False,
        CORS_ALLOWED_ORIGINS=["https://moefront.com"],
    )
    def test_prod_allowed_origin_gets_cors_header(self):
        resp = self.client.get("/api/messages/", HTTP_ORIGIN="https://moefront.com")
        self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), "https://moefront.com")

    @override_settings(
        CORS_ALLOW_ALL_ORIGINS=False,
        CORS_ALLOWED_ORIGINS=["https://moefront.com"],
    )
    def test_prod_foreign_origin_gets_no_cors_header(self):
        resp = self.client.get("/api/messages/", HTTP_ORIGIN="https://evil.example")
        self.assertNotIn("Access-Control-Allow-Origin", resp.headers)

    @override_settings(
        CORS_ALLOW_ALL_ORIGINS=False,
        CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
    )
    def test_dev_localhost_origin_allowed(self):
        resp = self.client.get("/api/messages/", HTTP_ORIGIN="http://localhost:5173")
        self.assertEqual(
            resp.headers.get("Access-Control-Allow-Origin"), "http://localhost:5173"
        )


class AllowedHostsHttpTest(TestCase):
    """Host validation against the production ALLOWED_HOSTS set (spec
    backend-deployment): moefront.com + www.moefront.com accepted,
    api.moefront.com rejected with 400."""

    PROD_HOSTS = ["moefront.com", "www.moefront.com", "localhost", "127.0.0.1"]

    @override_settings(ALLOWED_HOSTS=PROD_HOSTS)
    def test_host_moefront_com_allowed(self):
        resp = self.client.get("/api/messages/", HTTP_HOST="moefront.com")
        self.assertEqual(resp.status_code, 200)

    @override_settings(ALLOWED_HOSTS=PROD_HOSTS)
    def test_host_www_moefront_com_allowed(self):
        resp = self.client.get("/api/messages/", HTTP_HOST="www.moefront.com")
        self.assertEqual(resp.status_code, 200)

    @override_settings(ALLOWED_HOSTS=PROD_HOSTS)
    def test_host_api_moefront_com_rejected(self):
        resp = self.client.get("/api/messages/", HTTP_HOST="api.moefront.com")
        self.assertEqual(resp.status_code, 400)


class WhiteNoiseConfigTest(SimpleTestCase):
    def test_whitenoise_middleware_present_after_security(self):
        middleware = settings_module.MIDDLEWARE
        self.assertIn("whitenoise.middleware.WhiteNoiseMiddleware", middleware)
        self.assertLess(
            middleware.index("django.middleware.security.SecurityMiddleware"),
            middleware.index("whitenoise.middleware.WhiteNoiseMiddleware"),
        )

    def test_staticfiles_storage_is_whitenoise_compressed_manifest(self):
        self.assertEqual(
            settings_module.STORAGES["staticfiles"]["BACKEND"],
            "whitenoise.storage.CompressedManifestStaticFilesStorage",
        )