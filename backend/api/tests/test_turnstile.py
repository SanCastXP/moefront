"""Server-side Turnstile validation tests (T3).

Spec api-applicants: when TURNSTILE_SECRET_KEY is configured, POST
/api/applicants/ must verify the submitted turnstile token via Cloudflare
siteverify; missing/invalid tokens return 400 and nothing is persisted. When
no secret is configured, validation is skipped.
"""

from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings

from api.models import Applicant

SECRET = "test-turnstile-secret"


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return self._payload.encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _valid_payload():
    return {
        "email": "join@example.com",
        "mediums": "discord",
        "duration": "6 months",
        "join_reason": "love the site",
        "origin": "twitter",
    }


@override_settings(TURNSTILE_SECRET_KEY=SECRET)
class TurnstileValidationTest(TestCase):
    def setUp(self):
        cache.clear()

    def test_missing_token_returns_400_and_does_not_persist(self):
        with patch("api.turnstile.urlopen") as mock_urlopen:
            resp = self.client.post(
                "/api/applicants/", _valid_payload(), content_type="application/json"
            )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"], "Invalid or missing Turnstile token.")
        self.assertEqual(Applicant.objects.count(), 0)
        mock_urlopen.assert_not_called()

    def test_invalid_token_returns_400_and_does_not_persist(self):
        with patch(
            "api.turnstile.urlopen", return_value=FakeResponse('{"success": false}')
        ) as mock_urlopen:
            resp = self.client.post(
                "/api/applicants/",
                {**_valid_payload(), "turnstile_token": "bad-token"},
                content_type="application/json",
            )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Applicant.objects.count(), 0)
        mock_urlopen.assert_called_once()

    def test_valid_token_returns_201_and_persists(self):
        with patch(
            "api.turnstile.urlopen", return_value=FakeResponse('{"success": true}')
        ):
            resp = self.client.post(
                "/api/applicants/",
                {**_valid_payload(), "turnstile_token": "good-token"},
                content_type="application/json",
            )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Applicant.objects.count(), 1)


class TurnstileSkipTest(TestCase):
    @override_settings(TURNSTILE_SECRET_KEY="")
    def test_no_secret_skips_validation_and_returns_201(self):
        cache.clear()
        with patch("api.turnstile.urlopen") as mock_urlopen:
            resp = self.client.post(
                "/api/applicants/", _valid_payload(), content_type="application/json"
            )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Applicant.objects.count(), 1)
        mock_urlopen.assert_not_called()