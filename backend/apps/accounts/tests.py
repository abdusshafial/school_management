from datetime import timedelta

from django.conf import settings
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from .models import User


class SessionTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.secret = "test-only-passphrase-for-session"
        self.user = User.objects.create_user("registrar", password=self.secret, role=User.Role.REGISTRAR)
        self.csrf = self.client.get("/api/v1/auth/csrf/").json()["csrfToken"]
        self.cookie = settings.REFRESH_COOKIE_NAME

    def post(self, action, data=None):
        return self.client.post(
            f"/api/v1/auth/{action}/", data or {}, format="json", HTTP_X_CSRFTOKEN=self.csrf
        )

    def test_cookie_rotates_retries_and_is_revoked_on_logout(self):
        login = self.post("login", {"username": self.user.username, "password": self.secret})
        self.assertEqual(login.status_code, 200, login.content)
        self.assertNotIn("refresh", login.json())
        original = login.cookies[self.cookie]
        self.assertTrue(original["httponly"])
        self.assertEqual(original["samesite"], "Lax")

        token = AccessToken(login.json()["access"])
        token.set_exp(lifetime=timedelta(seconds=-1))
        expired = self.client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(expired.status_code, 401)

        refresh = self.post("refresh")
        self.assertEqual(refresh.status_code, 200, refresh.content)
        self.assertNotIn("refresh", refresh.json())
        rotated = refresh.cookies[self.cookie].value
        self.assertNotEqual(rotated, original.value)
        me = self.client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {refresh.json()['access']}")
        self.assertEqual(me.json()["role"], User.Role.REGISTRAR)

        self.client.cookies[self.cookie] = original.value
        self.assertEqual(self.post("refresh").status_code, 401)
        self.client.cookies[self.cookie] = rotated
        logout = self.post("logout")
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(logout.cookies[self.cookie]["max-age"], 0)
        self.client.cookies[self.cookie] = rotated
        self.assertEqual(self.post("refresh").status_code, 401)

    def test_cookie_endpoints_require_csrf(self):
        for action in ("login", "refresh", "logout"):
            with self.subTest(action=action):
                response = self.client.post(f"/api/v1/auth/{action}/", {}, format="json")
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["code"], "csrf_failed")
