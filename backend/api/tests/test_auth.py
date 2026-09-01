"""Token authentication tests (T9, spec api-auth).

Valid staff credentials return a token that authenticates admin endpoints;
invalid credentials return 400; protected endpoints without a token return 401.
Existing implementation — verified, not rebuilt.
"""

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()


class TokenAuthTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="staff", email="staff@moefront.com", password="pass12345"
        )
        cls.user.is_staff = True
        cls.user.save()

    def test_valid_login_returns_token_that_authenticates(self):
        resp = self.client.post(
            "/api/token/", {"username": "staff", "password": "pass12345"}
        )
        self.assertEqual(resp.status_code, 200)
        token = resp.json().get("token")
        self.assertTrue(token)

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        applicants = self.client.get("/api/applicants/")
        self.assertEqual(applicants.status_code, 200)

    def test_wrong_password_returns_400_without_token(self):
        resp = self.client.post(
            "/api/token/", {"username": "staff", "password": "wrong-password"}
        )
        self.assertEqual(resp.status_code, 400)
        self.assertNotIn("token", resp.json())

    def test_protected_endpoint_without_token_returns_401(self):
        resp = self.client.get("/api/bans/")
        self.assertEqual(resp.status_code, 401)