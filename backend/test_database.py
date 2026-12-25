import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.database import database


class TestDatabaseMigrations(unittest.TestCase):
    def test_legacy_reset_tokens_are_migrated_as_hashes(self):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as file:
            database_path = Path(file.name)

        connection = sqlite3.connect(database_path)
        try:
            connection.execute(
                """
                CREATE TABLE password_reset_tokens (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    token TEXT NOT NULL UNIQUE,
                    expires_at TEXT NOT NULL,
                    used INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            connection.execute(
                """
                INSERT INTO password_reset_tokens (
                    user_id, token, expires_at, used
                )
                VALUES (1, 'legacy-token', '2026-12-19 10:00:00', 0)
                """
            )
            connection.commit()
        finally:
            connection.close()

        try:
            with (
                patch.object(database, "DATABASE_NAME", database_path),
                patch.dict(os.environ, {"DATABASE_URL": ""}),
            ):
                database.init_db()

            connection = sqlite3.connect(database_path)
            try:
                token_hash, used_at = connection.execute(
                    """
                    SELECT token_hash, used_at
                    FROM password_reset_tokens
                    """
                ).fetchone()
            finally:
                connection.close()

            self.assertNotEqual(token_hash, "legacy-token")
            self.assertEqual(len(token_hash), 64)
            self.assertIsNone(used_at)
        finally:
            database_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
