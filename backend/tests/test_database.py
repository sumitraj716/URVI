import os
import unittest
from unittest.mock import patch

from sqlalchemy.exc import OperationalError

from backend.database import database_ready, database_url, engine


class ConfigurationTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_default_uses_project_socket(self) -> None:
        url = database_url()
        self.assertEqual(url.database, "urvi")
        self.assertTrue(url.query["host"].endswith("/.local/postgres"))

    @patch.dict(os.environ, DATABASE_URL="postgresql://db.example/other")
    def test_override_selects_psycopg(self) -> None:
        url = database_url()
        self.assertEqual(url.drivername, "postgresql+psycopg")
        self.assertEqual(url.host, "db.example")
        self.assertEqual(url.database, "other")

    def test_rejects_invalid_overrides_without_echoing_input(self) -> None:
        for raw in ("", "invalid", "sqlite:///other", "postgresql://db.example"):
            with self.subTest(raw=raw), patch.dict(os.environ, DATABASE_URL=raw):
                with self.assertRaisesRegex(ValueError, "^DATABASE_URL must specify a PostgreSQL database$"):
                    database_url()

    def test_connection_failure(self) -> None:
        failure = OperationalError(None, None, Exception("private information"))
        with patch.object(engine, "connect", side_effect=failure):
            self.assertFalse(database_ready())
