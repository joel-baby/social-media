import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import database_engine
from app.main import app
from app.models import Post, User


class ApiIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict("os.environ", {"SESSION_COOKIE_SECURE": "true"}))
        self.client = self.new_client()
        self.usernames = []
        self.addCleanup(self.delete_test_users)

    def new_client(self):
        return self.enterContext(TestClient(
            app, base_url="https://testserver", client=(uuid4().hex, 50000),
            headers={"X-Commonplace-CSRF": "1"},
        ))

    def delete_test_users(self):
        with Session(database_engine()) as session:
            users = select(User.id).where(User.username.in_(self.usernames))
            session.execute(delete(Post).where(Post.user_id.in_(users)))
            session.execute(delete(User).where(User.username.in_(self.usernames)))
            session.commit()

    def register(self):
        username = "ci_" + uuid4().hex[:20]
        self.usernames.append(username)
        credentials = {"username": username, "password": uuid4().hex}
        registration = {**credentials, "email": f"{username}@example.com"}
        response = self.client.post("/auth/register", json=registration)
        self.assertEqual(response.status_code, 201, response.text)
        return registration, credentials, response.json()

    def login(self, credentials, client=None):
        response = (client or self.client).post("/auth/login", json=credentials)
        self.assertEqual(response.status_code, 200, response.text)
        return response

    def test_registration_login_and_profile(self):
        registration, credentials, profile = self.register()
        self.assertEqual(profile["username"], registration["username"])
        self.assertNotIn("hashed_password", profile)
        self.assertEqual(self.client.post("/auth/register", json=registration).status_code, 409)
        invalid_credentials = {**credentials, "password": "incorrect"}
        self.assertEqual(self.client.post("/auth/login", json=invalid_credentials).status_code, 401)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)

        login = self.login(credentials)
        self.assertEqual(login.json(), profile)
        cookie = login.headers["set-cookie"].lower()
        for attribute in ("__host-commonplace_session=", "httponly", "secure", "samesite=lax"):
            self.assertIn(attribute, cookie)
        response = self.client.get("/auth/me")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), profile)

    def test_logout_revokes_session_and_rejects_missing_csrf_header(self):
        _, credentials, _ = self.register()
        self.login(credentials)
        cookie_name = "__Host-commonplace_session"
        other_client = self.new_client()
        other_client.cookies.set(cookie_name, self.client.cookies[cookie_name])
        self.assertEqual(other_client.get("/auth/me").status_code, 200)

        blocked = self.client.post("/auth/logout", headers={"X-Commonplace-CSRF": ""})
        self.assertEqual(blocked.status_code, 403)
        cross_site = self.client.post("/auth/logout", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(cross_site.status_code, 403)
        self.assertEqual(self.client.get("/auth/me").status_code, 200)

        self.assertEqual(self.client.post("/auth/logout").status_code, 204)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)
        self.assertEqual(other_client.get("/auth/me").status_code, 401)

    def test_expired_session_is_rejected(self):
        _, credentials, _ = self.register()
        self.login(credentials)
        expired = datetime.now(UTC) + timedelta(minutes=31)
        with patch("app.auth_sessions.datetime", wraps=datetime) as clock:
            clock.now.return_value = expired
            self.assertEqual(self.client.get("/auth/me").status_code, 401)

    def test_registration_limit_uses_client_address(self):
        now = datetime.now(UTC).replace(minute=10, second=0, microsecond=0)
        with (
            patch("app.auth_limits.datetime", wraps=datetime) as clock,
            patch("app.auth_limits.randrange", return_value=1),
        ):
            clock.now.return_value = now
            registration, _, _ = self.register()
            for _ in range(4):
                self.assertEqual(
                    self.client.post("/auth/register", json=registration).status_code, 409
                )
            blocked = self.client.post(
                "/auth/register", json=registration, headers={"X-Forwarded-For": "192.0.2.1"}
            )
            self.assertEqual(blocked.status_code, 429)
            self.assertEqual(blocked.headers["Retry-After"], "3000")

    def test_login_limit_follows_username_across_clients_and_resets(self):
        _, credentials, _ = self.register()
        incorrect = {**credentials, "password": "incorrect"}
        other_client = self.new_client()
        now = datetime.now(UTC).replace(second=10, microsecond=0)
        with (
            patch("app.auth_limits.datetime", wraps=datetime) as clock,
            patch("app.auth_limits.randrange", return_value=1),
        ):
            clock.now.return_value = now
            for _ in range(10):
                self.assertEqual(self.client.post("/auth/login", json=incorrect).status_code, 401)
            blocked = other_client.post("/auth/login", json=credentials)
            self.assertEqual(blocked.status_code, 429)
            self.assertEqual(blocked.headers["Retry-After"], "50")
            clock.now.return_value = now + timedelta(minutes=1)
            self.assertEqual(other_client.post("/auth/login", json=credentials).status_code, 200)

    def test_staging_rate_limits_use_separate_authenticated_ip_buckets(self):
        registration, _, _ = self.register()
        first_addr = f"2001:db8::{uuid4().hex[:4]}:{uuid4().hex[:4]}"
        second_addr = f"2001:db8::{uuid4().hex[:4]}:{uuid4().hex[:4]}"
        proxy_headers = {
            "X-Commonplace-Proxy": "test-proxy-secret",
            "X-Forwarded-For": "192.0.2.50",
        }
        now = datetime.now(UTC).replace(minute=10, second=0, microsecond=0)
        with (
            patch.dict("os.environ", {"STAGING_PROXY_SECRET": "test-proxy-secret"}),
            patch("app.auth_limits.datetime", wraps=datetime) as clock,
            patch("app.auth_limits.randrange", return_value=1),
        ):
            clock.now.return_value = now
            self.assertEqual(
                self.client.post(
                    "/auth/register", json=registration, headers=proxy_headers
                ).status_code, 403
            )
            first = {**proxy_headers, "X-Commonplace-Client-IP": first_addr}
            second = {**proxy_headers, "X-Commonplace-Client-IP": second_addr}
            for _ in range(5):
                self.assertEqual(
                    self.client.post("/auth/register", json=registration, headers=first).status_code,
                    409,
                )
            blocked = self.client.post("/auth/register", json=registration, headers=first)
            self.assertEqual(blocked.status_code, 429)
            self.assertEqual(blocked.headers["Retry-After"], "3000")
            self.assertEqual(
                self.client.post("/auth/register", json=registration, headers=second).status_code,
                409,
            )

    def test_public_feed_and_author_only_deletion(self):
        _, author_credentials, author = self.register()
        _, visitor_credentials, _ = self.register()
        guest = self.new_client()
        visitor = self.new_client()
        self.login(author_credentials)
        self.login(visitor_credentials, client=visitor)

        self.assertEqual(guest.post("/posts", json={"content": "Unauthenticated"}).status_code, 401)
        blank = self.client.post("/posts", json={"content": "  "})
        self.assertEqual(blank.status_code, 422)

        response = self.client.post("/posts", json={"content": "A CI post"})
        self.assertEqual(response.status_code, 201, response.text)
        post = response.json()
        self.assertEqual(post["username"], author["username"])
        self.assertEqual(post["content"], "A CI post")
        self.assertTrue(post["created_at"])
        path = f"/posts/{post['id']}"

        feed = guest.get("/posts")
        self.assertEqual(feed.status_code, 200, feed.text)
        self.assertIn(post, feed.json())
        detail = guest.get(path)
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json(), post)

        self.assertEqual(guest.delete(path).status_code, 401)
        self.assertEqual(visitor.delete(path).status_code, 403)
        self.assertEqual(self.client.delete(path, headers={"X-Commonplace-CSRF": ""}).status_code, 403)
        self.assertEqual(self.client.delete(path).status_code, 204)
        self.assertEqual(guest.get(path).status_code, 404)
