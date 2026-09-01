"""seed_superuser management command tests (T6).

Spec api-admin: the command seeds a superuser from DJANGO_SUPERUSER_* env vars
idempotently (staff+superuser flags), errors on nothing, and is a no-op with an
informative message when the vars are unset.
"""

import os
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

User = get_user_model()

SUPERUSER_ENV = {
    "DJANGO_SUPERUSER_USERNAME": "admin",
    "DJANGO_SUPERUSER_EMAIL": "admin@moefront.com",
    "DJANGO_SUPERUSER_PASSWORD": "test-password-123",
}


class SeedSuperuserTest(TestCase):
    def _seed(self):
        out = StringIO()
        call_command("seed_superuser", stdout=out)
        return out.getvalue()

    @patch.dict(os.environ, SUPERUSER_ENV)
    def test_seed_creates_superuser_with_flags(self):
        self._seed()
        user = User.objects.get(username="admin")
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertEqual(user.email, "admin@moefront.com")

    @patch.dict(os.environ, SUPERUSER_ENV)
    def test_seed_twice_is_idempotent(self):
        self._seed()
        self._seed()  # must not raise
        self.assertEqual(User.objects.filter(username="admin").count(), 1)

    @patch.dict(
        os.environ,
        {
            "DJANGO_SUPERUSER_USERNAME": "",
            "DJANGO_SUPERUSER_EMAIL": "",
            "DJANGO_SUPERUSER_PASSWORD": "",
        },
    )
    def test_no_vars_is_noop_with_message(self):
        out = self._seed()
        self.assertEqual(User.objects.count(), 0)
        self.assertIn("not set", out)