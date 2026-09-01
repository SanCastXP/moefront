"""IP ban enforcement tests (T2).

Spec api-messages: POST /api/messages/ must return 403 when the client IP has
a Ban with until in the future, checked before rate-limit caching and before
persisting. Absent or expired bans must not block.
"""

from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from api.models import Ban, Message


class BanEnforcementTest(TestCase):
    def setUp(self):
        cache.clear()

    def _post_message(self):
        return self.client.post(
            "/api/messages/",
            {"name": "tester", "content": "hello world"},
            content_type="application/json",
        )

    def test_active_ban_returns_403_and_does_not_persist(self):
        Ban.objects.create(
            ip="127.0.0.1",
            until=timezone.now() + timedelta(hours=1),
            reason="spam",
        )
        resp = self._post_message()
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(
            resp.json()["detail"], "You are banned from posting."
        )
        self.assertEqual(Message.objects.count(), 0)

    def test_expired_ban_allows_message(self):
        Ban.objects.create(
            ip="127.0.0.1",
            until=timezone.now() - timedelta(hours=1),
            reason="old spam",
        )
        resp = self._post_message()
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Message.objects.count(), 1)

    def test_no_ban_allows_message(self):
        resp = self._post_message()
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Message.objects.count(), 1)