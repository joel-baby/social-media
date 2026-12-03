import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import database_engine
from app.main import app
from app.models import Post, User


class ApiIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(app))
        self.usernames = []
        self.addCleanup(self.delete_test_users)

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

    def login(self, credentials):
        response = self.client.post("/auth/login", json=credentials)
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def test_registration_login_and_profile(self):
        registration, credentials, profile = self.register()
        self.assertEqual(profile["username"], registration["username"])
        self.assertNotIn("hashed_password", profile)
        self.assertEqual(self.client.post("/auth/register", json=registration).status_code, 409)
        invalid_credentials = {**credentials, "password": "incorrect"}
        self.assertEqual(self.client.post("/auth/login", json=invalid_credentials).status_code, 401)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)

        response = self.client.get("/auth/me", headers=self.login(credentials))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), profile)

    def test_public_feed_and_author_only_deletion(self):
        _, author_credentials, author = self.register()
        _, visitor_credentials, _ = self.register()
        author_headers = self.login(author_credentials)
        visitor_headers = self.login(visitor_credentials)

        self.assertEqual(self.client.post("/posts", json={"content": "Unauthenticated"}).status_code, 401)
        blank = self.client.post("/posts", json={"content": "  "}, headers=author_headers)
        self.assertEqual(blank.status_code, 422)

        response = self.client.post("/posts", json={"content": "A CI post"}, headers=author_headers)
        self.assertEqual(response.status_code, 201, response.text)
        post = response.json()
        self.assertEqual(post["username"], author["username"])
        self.assertEqual(post["content"], "A CI post")
        self.assertTrue(post["created_at"])
        path = f"/posts/{post['id']}"

        feed = self.client.get("/posts")
        self.assertEqual(feed.status_code, 200, feed.text)
        self.assertIn(post, feed.json())
        detail = self.client.get(path)
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json(), post)

        self.assertEqual(self.client.delete(path).status_code, 401)
        self.assertEqual(self.client.delete(path, headers=visitor_headers).status_code, 403)
        self.assertEqual(self.client.delete(path, headers=author_headers).status_code, 204)
        self.assertEqual(self.client.get(path).status_code, 404)
