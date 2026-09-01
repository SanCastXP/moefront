"""End-to-end API endpoint tests (T9, spec Integration).

Frontend-facing flows: messages GET/POST (+rate limit 429), posters GET/POST
(admin-gated), applicants GET (staff) / POST, bans CRUD + remove/purge.
"""

from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from PIL import Image
from rest_framework.test import APITestCase
from rest_framework.test import APIClient

from api.models import Ban, Message, Poster

User = get_user_model()


def make_png_bytes():
    buf = BytesIO()
    Image.new("RGB", (2, 2), color=(255, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()


class MessagesEndpointTest(APITestCase):
    def setUp(self):
        cache.clear()

    def test_get_messages_returns_paginated_list(self):
        Message.objects.create(ip="127.0.0.1", name="anon", content="first post")
        resp = self.client.get("/api/messages/")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["results"][0]["content"], "first post")

    def test_post_message_then_appears_in_list(self):
        resp = self.client.post(
            "/api/messages/",
            {"name": "tester", "content": "hello world"},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        listing = self.client.get("/api/messages/").json()
        self.assertEqual(listing["count"], 1)
        self.assertEqual(listing["results"][0]["content"], "hello world")

    def test_second_post_within_rate_limit_returns_429(self):
        first = self.client.post(
            "/api/messages/",
            {"name": "tester", "content": "first"},
            content_type="application/json",
        )
        self.assertEqual(first.status_code, 201)
        second = self.client.post(
            "/api/messages/",
            {"name": "tester", "content": "second"},
            content_type="application/json",
        )
        self.assertEqual(second.status_code, 429)

    def test_remove_messages_by_ids(self):
        msg = Message.objects.create(ip="127.0.0.1", content="to delete")
        client = APIClient()
        client.force_authenticate(user=self._staff())
        resp = client.post(
            "/api/messages/remove/", {"ids": [msg.id]}, format="json"
        )
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(Message.objects.count(), 0)

    def test_purge_messages_by_ips(self):
        Message.objects.create(ip="203.0.113.5", content="to purge")
        client = APIClient()
        client.force_authenticate(user=self._staff())
        resp = client.post(
            "/api/messages/purge/", {"ips": ["203.0.113.5"]}, format="json"
        )
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(Message.objects.count(), 0)

    @staticmethod
    def _staff():
        user = User.objects.create_user(
            username="staff-msg", password="pass12345"
        )
        user.is_staff = True
        user.save()
        return user


class PostersEndpointTest(APITestCase):
    def test_get_posters_is_public(self):
        resp = self.client.get("/api/posters/")
        self.assertEqual(resp.status_code, 200)

    def test_post_poster_without_auth_returns_401(self):
        resp = self.client.post(
            "/api/posters/",
            {"image": "x", "alt_text": "nope"},
            format="multipart",
        )
        self.assertEqual(resp.status_code, 401)

    def test_post_poster_with_staff_auth_returns_201(self):
        user = User.objects.create_user(
            username="staff-poster", password="pass12345"
        )
        user.is_staff = True
        user.save()
        client = APIClient()
        client.force_authenticate(user=user)
        resp = client.post(
            "/api/posters/",
            {"image": self._png(), "alt_text": "a poster"},
            format="multipart",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Poster.objects.count(), 1)

    @staticmethod
    def _png():
        from django.core.files.uploadedfile import SimpleUploadedFile

        return SimpleUploadedFile(
            "poster.png", make_png_bytes(), content_type="image/png"
        )


class ApplicantsEndpointTest(APITestCase):
    def setUp(self):
        cache.clear()

    def test_get_applicants_requires_staff(self):
        anon = self.client.get("/api/applicants/")
        self.assertEqual(anon.status_code, 401)

        user = User.objects.create_user(username="staff-app", password="pass12345")
        user.is_staff = True
        user.save()
        client = APIClient()
        client.force_authenticate(user=user)
        authed = client.get("/api/applicants/")
        self.assertEqual(authed.status_code, 200)

    def test_post_applicant_without_secret_returns_201(self):
        resp = self.client.post(
            "/api/applicants/",
            {
                "email": "join@example.com",
                "mediums": "discord",
                "duration": "6 months",
                "join_reason": "love the site",
                "origin": "twitter",
            },
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)


class BansEndpointTest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="staff-ban", password="pass12345")
        self.user.is_staff = True
        self.user.save()
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_create_ban_and_list(self):
        resp = self.client.post(
            "/api/bans/",
            {
                "ip": "198.51.100.7",
                "until": (timezone.now() + timedelta(days=1)).isoformat(),
                "reason": "spam",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        listing = self.client.get("/api/bans/").json()
        self.assertEqual(listing["count"], 1)
        self.assertEqual(listing["results"][0]["ip"], "198.51.100.7")

    def test_create_ban_missing_until_returns_400(self):
        resp = self.client.post(
            "/api/bans/", {"ip": "198.51.100.8", "reason": "spam"}, format="json"
        )
        self.assertEqual(resp.status_code, 400)

    def test_remove_and_purge_bans(self):
        ban = Ban.objects.create(
            ip="198.51.100.9", until=timezone.now() + timedelta(days=1), reason="spam"
        )
        removed = self.client.post("/api/bans/remove/", {"ids": [ban.id]}, format="json")
        self.assertEqual(removed.status_code, 204)
        self.assertEqual(Ban.objects.count(), 0)

        Ban.objects.create(
            ip="198.51.100.10", until=timezone.now() + timedelta(days=1), reason="spam"
        )
        purged = self.client.post(
            "/api/bans/purge/", {"ips": ["198.51.100.10"]}, format="json"
        )
        self.assertEqual(purged.status_code, 204)
        self.assertEqual(Ban.objects.count(), 0)