import unittest
from app.config import Settings


class TestConfigSafeguard(unittest.TestCase):
    def test_production_rejects_default_jwt(self):
        with self.assertRaisesRegex(ValueError, "Unsafe JWT_SECRET"):
            Settings(
                ENVIRONMENT="production",
                JWT_SECRET="change-me-in-production-use-32-char-random-string",
                DATABASE_URL="postgresql://writeflow:strong_pw@db:5432/writeflow",
            )

    def test_production_rejects_default_db_password(self):
        with self.assertRaisesRegex(ValueError, "Unsafe default database password"):
            Settings(
                ENVIRONMENT="production",
                JWT_SECRET="a" * 32,
                DATABASE_URL="postgresql://writeflow:changeme_strong_pw@db:5432/writeflow",
            )

    def test_production_accepts_strong_secrets(self):
        s = Settings(
            ENVIRONMENT="production",
            JWT_SECRET="a" * 32,
            DATABASE_URL="postgresql://writeflow:strong_pw@db:5432/writeflow",
        )
        self.assertEqual(s.ENVIRONMENT, "production")


if __name__ == "__main__":
    unittest.main()
