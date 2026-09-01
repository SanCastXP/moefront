"""Admin registration, serializer read-only fix and migration cleanliness (T5).

Spec api-admin: Applicant must be registered in django admin; the
ApplicantSerializer must treat ip/created_at as read-only so a client-supplied
ip is ignored; the app must ship a complete migration set with no pending
changes (CharField max_length checks resolved).
"""

from django.contrib import admin
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase

from api.models import Applicant


class ApplicantAdminTest(TestCase):
    def test_applicant_registered_in_admin(self):
        self.assertTrue(admin.site.is_registered(Applicant))


class ApplicantIpSpoofTest(TestCase):
    def setUp(self):
        cache.clear()

    def test_client_supplied_ip_is_ignored(self):
        resp = self.client.post(
            "/api/applicants/",
            {
                "ip": "8.8.8.8",
                "email": "join@example.com",
                "mediums": "discord",
                "duration": "6 months",
                "join_reason": "love the site",
                "origin": "twitter",
            },
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        applicant = Applicant.objects.get()
        self.assertEqual(applicant.ip, "127.0.0.1")
        self.assertNotEqual(applicant.ip, "8.8.8.8")


class MigrationsCleanTest(TestCase):
    def test_no_pending_migrations(self):
        # Raises SystemExit(1) when the app has ungenerated model changes.
        call_command("makemigrations", check=True, dry_run=True, verbosity=0)