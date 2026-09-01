"""End-to-end API endpoint tests (T9, spec Integration).

Frontend-facing flows: messages GET/POST (+rate limit 429), posters GET/POST
(admin-gated), applicants GET (staff) / POST, bans CRUD + remove/purge.
"""

from datetime import timedelta
from hashlib import sha256
from io import BytesIO
import shutil
import tempfile
from urllib.parse import urlparse

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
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


class MessagesTripcodeHttpTest(APITestCase):
    """HTTP-layer coverage for the tripcode flow (spec api-messages).

    Regression guard: the serializer must validate the PROCESSED tripcode
    (bypass segment or 8-char hash), never the raw submitted value, so raw
    values longer than max_length=8 must still POST 201.
    """

    def setUp(self):
        cache.clear()

    @override_settings(TRIPCODE_BYPASS="x")
    def test_bypass_separator_posts_201_and_stores_segment(self):
        resp = self.client.post(
            "/api/messages/",
            {"name": "tester", "tripcode": "name##pass", "content": "hello"},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Message.objects.latest("id").tripcode, "pass")

    @override_settings(TRIPCODE_BYPASS="x")
    def test_no_separator_posts_201_and_stores_hash(self):
        resp = self.client.post(
            "/api/messages/",
            {"name": "tester", "tripcode": "name", "content": "hello"},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            Message.objects.latest("id").tripcode,
            sha256(b"name").hexdigest()[:8],
        )

    @override_settings(TRIPCODE_BYPASS="x")
    def test_long_raw_value_without_separator_posts_201_and_stores_hash(self):
        raw = "a-very-long-raw-value-without-separator"
        resp = self.client.post(
            "/api/messages/",
            {"name": "tester", "tripcode": raw, "content": "hello"},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            Message.objects.latest("id").tripcode,
            sha256(raw.encode("ascii")).hexdigest()[:8],
        )

    @override_settings(TRIPCODE_BYPASS="x")
    def test_no_tripcode_posts_201_and_stores_empty(self):
        resp = self.client.post(
            "/api/messages/",
            {"name": "tester", "content": "hello"},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Message.objects.latest("id").tripcode, "")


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
        return SimpleUploadedFile(
            "poster.png", make_png_bytes(), content_type="image/png"
        )


class MediaServingTest(APITestCase):
    """Media URL + /media/ route contract (spec backend-deployment).

    Poster image URLs must start with /media/ (MEDIA_URL), the route must
    serve stored files with 200, and missing files must 404. Media root is
    isolated to a temp dir so tests never touch the real ./data/media.
    """

    def setUp(self):
        self._media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self._media_root, ignore_errors=True)
        self._media_override = override_settings(MEDIA_ROOT=self._media_root)
        self._media_override.enable()

    def tearDown(self):
        self._media_override.disable()
        super().tearDown()

    def _upload_poster(self):
        user = User.objects.create_user(username="staff-media", password="pass12345")
        user.is_staff = True
        user.save()
        client = APIClient()
        client.force_authenticate(user=user)
        return client.post(
            "/api/posters/",
            {
                "image": SimpleUploadedFile(
                    "poster.png", make_png_bytes(), content_type="image/png"
                ),
                "alt_text": "media test",
            },
            format="multipart",
        )

    def test_media_route_serves_uploaded_poster(self):
        uploaded = self._upload_poster()
        self.assertEqual(uploaded.status_code, 201)
        path = urlparse(self.client.get("/api/posters/").json()["results"][0]["image"]).path
        served = self.client.get(path)
        self.assertEqual(served.status_code, 200)
        self.assertEqual(served["Content-Type"], "image/png")

    def test_media_route_missing_file_returns_404(self):
        resp = self.client.get("/media/posters/does-not-exist.png")
        self.assertEqual(resp.status_code, 404)

    def test_poster_list_image_url_starts_with_media(self):
        self._upload_poster()
        listing = self.client.get("/api/posters/").json()
        self.assertEqual(listing["count"], 1)
        path = urlparse(listing["results"][0]["image"]).path
        self.assertTrue(path.startswith("/media/"))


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