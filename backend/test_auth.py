import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

with patch.dict(os.environ, {"SECRET_KEY": "test-secret-key-with-at-least-32-bytes"}):
    from backend.routers.auth import router
    from backend.services.auth_service import hash_password, verify_password
    from backend.utils.security import create_access_token


class TestPasswordChange(unittest.TestCase):
    def setUp(self):
        temporary_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.database_path = Path(temporary_file.name)
        temporary_file.close()

        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE password_reset_tokens (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    token_hash TEXT NOT NULL UNIQUE,
                    expires_at TEXT NOT NULL,
                    used_at TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "INSERT INTO users (id, name, email, password_hash) "
                "VALUES (?, ?, ?, ?)",
                (1, "Test User", "test@example.com", hash_password("old-pass")),
            )
            connection.commit()
        finally:
            connection.close()

        self.app = FastAPI()
        self.app.include_router(router)
        self.client = TestClient(self.app)
        self.connection_patch = patch(
            "backend.routers.auth.get_connection",
            side_effect=lambda: sqlite3.connect(self.database_path),
        )
        self.connection_patch.start()
        self.addCleanup(self.connection_patch.stop)
        self.addCleanup(self.database_path.unlink, missing_ok=True)
        self.headers = {
            "Authorization": "Bearer "
            + create_access_token({"sub": "1", "name": "Test User"})
        }

    def stored_password_hash(self):
        connection = sqlite3.connect(self.database_path)
        try:
            return connection.execute(
                "SELECT password_hash FROM users WHERE id = 1"
            ).fetchone()[0]
        finally:
            connection.close()

    def tearDown(self):
        self.client.close()

    def test_change_password_replaces_old_hash(self):
        response = self.client.post(
            "/auth/change-password",
            headers=self.headers,
            json={
                "current_password": "old-pass",
                "new_password": "new-pass",
            },
        )

        self.assertEqual(response.status_code, 200)
        password_hash = self.stored_password_hash()
        self.assertTrue(verify_password("new-pass", password_hash))
        self.assertFalse(verify_password("old-pass", password_hash))

    def test_login_accepts_email_with_different_case(self):
        response = self.client.post(
            "/auth/login",
            json={"email": "TEST@EXAMPLE.COM", "password": "old-pass"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["email"], "test@example.com")

    def test_wrong_current_password_does_not_change_hash(self):
        old_hash = self.stored_password_hash()

        response = self.client.post(
            "/auth/change-password",
            headers=self.headers,
            json={
                "current_password": "wrong-pass",
                "new_password": "new-pass",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.stored_password_hash(), old_hash)

    def test_change_password_requires_authentication(self):
        response = self.client.post(
            "/auth/change-password",
            json={
                "current_password": "old-pass",
                "new_password": "new-pass",
            },
        )

        self.assertIn(response.status_code, (401, 403))

    
    def test_password_reset_uses_schema_and_one_time_token(self):
        env = {"BREVO_API_KEY": "test-key", "MAIL_FROM": "test@example.com"}
        with patch.dict(os.environ, env), patch(
            "backend.routers.auth.send_reset_email"
        ) as send_email:
            response = self.client.post(
                "/auth/forgot-password",
                json={"email": "test@example.com"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("reset_token", response.json())
        reset_token = send_email.call_args.args[1]

        connection = sqlite3.connect(self.database_path)
        try:
            stored_token_hash = connection.execute(
                "SELECT token_hash FROM password_reset_tokens"
            ).fetchone()[0]
        finally:
            connection.close()

        self.assertNotEqual(stored_token_hash, reset_token)

        response = self.client.post(
            "/auth/reset-password",
            json={"token": reset_token, "new_password": "new-pass"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(verify_password("new-pass", self.stored_password_hash()))

        response = self.client.post(
            "/auth/reset-password",
            json={"token": reset_token, "new_password": "another-pass"},
        )
        self.assertEqual(response.status_code, 400)