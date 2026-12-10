import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.main import _RATE_BUCKETS, app


class TestWriteFlowAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls._tmp.close()
        cls.engine = create_engine(
            f"sqlite:///{cls._tmp.name}",
            connect_args={"check_same_thread": False},
        )
        cls.TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

        def override_get_db():
            db = cls.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        cls.engine.dispose()
        if os.path.exists(cls._tmp.name):
            os.unlink(cls._tmp.name)

    def setUp(self):
        _RATE_BUCKETS.clear()

    def test_health(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

    def test_serves_web_frontend_and_config(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("WriteFlow AI", r.text)
        r_cfg = self.client.get("/config.js")
        self.assertEqual(r_cfg.status_code, 200)
        self.assertIn("WRITEFLOW_API_BASE", r_cfg.text)

    def test_full_auth_check_feedback_and_erasure_flow(self):
        email = "tester@example.com"
        password = "StrongPassword123!"

        # Consent required
        r = self.client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "data_improvement_consent": False},
        )
        self.assertEqual(r.status_code, 400)

        # Register
        r = self.client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "data_improvement_consent": True},
        )
        self.assertEqual(r.status_code, 200)
        token = r.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Forgot password should never crash even with default settings
        r = self.client.post("/api/v1/auth/forgot-password", json={"email": email})
        self.assertEqual(r.status_code, 200)

        # Check text with offline rules (mock LanguageTool HTTP to avoid external network)
        with patch("app.engine.httpx.AsyncClient.post", new=AsyncMock(side_effect=RuntimeError("offline"))):
            r = self.client.post(
                "/api/v1/check",
                headers=headers,
                json={"text": "In order to test, teh report was written by me.", "mode": "fluent"},
            )
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIn("issues", body)
        self.assertIn("stats", body)
        self.assertGreater(body["stats"]["word_count"], 0)
        self.assertTrue(any("category" in iss for iss in body["issues"]))
        self.assertIsNotNone(body["log_id"])

        # Regression: "Still not worked," + "wasn't worked" rules + fast mode + en-GB + tech whitelist
        with patch("app.engine.httpx.AsyncClient.post", new=AsyncMock(side_effect=RuntimeError("offline"))):
            r = self.client.post(
                "/api/v1/check",
                headers=headers,
                json={
                    "text": "Still not worked, we need to check fastapi and jwt in our repo. It wasn't worked properly.",
                    "mode": "fluent",
                    "lang": "en-GB",
                    "fast": True,
                },
            )
        self.assertEqual(r.status_code, 200)
        reg_body = r.json()
        self.assertTrue(any(iss.get("rule_id") == "STILL_NOT_WORKED" for iss in reg_body["issues"]))
        self.assertTrue(any(iss.get("rule_id") == "AUX_WORKED_MISMATCH" for iss in reg_body["issues"]))
        self.assertFalse(any(iss.get("rule_id") == "SPELL_OFFLINE" for iss in reg_body["issues"]))
        self.assertIn("Still not working.", reg_body["corrected"])
        self.assertIn("didn't work properly", reg_body["corrected"])

        # Common grammar rules check
        with patch("app.engine.httpx.AsyncClient.post", new=AsyncMock(side_effect=RuntimeError("offline"))):
            r = self.client.post(
                "/api/v1/check",
                headers=headers,
                json={"text": "He don't know it could of been more better.", "mode": "fluent", "fast": True},
            )
        self.assertEqual(r.status_code, 200)
        rule_ids = {iss.get("rule_id") for iss in r.json()["issues"]}
        self.assertIn("SUBJ_DONT_DOESNT", rule_ids)
        self.assertIn("MODAL_OF_HAVE", rule_ids)
        self.assertIn("DOUBLE_COMPARATIVE", rule_ids)

        # Feedback
        r = self.client.post(
            "/api/v1/feedback",
            headers=headers,
            json={"log_id": body["log_id"], "accepted": True},
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["accepted"])

        # Learn + Rules flywheel: repeat an accepted fix twice -> appears in /rules
        for _ in range(2):
            r = self.client.post(
                "/api/v1/learn",
                headers=headers,
                json={"original": "kindly revert back", "corrected": "please reply", "mode": "professional"},
            )
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["status"], "ok")

        r = self.client.get("/api/v1/rules")
        self.assertEqual(r.status_code, 200)
        rules_data = r.json()
        self.assertGreaterEqual(rules_data["count"], 7)
        self.assertTrue(any(item["original"] == "kindly revert back" for item in rules_data["rules"]))

        # Guest /try + /stats
        with patch("app.engine.httpx.AsyncClient.post", new=AsyncMock(side_effect=RuntimeError("offline"))):
            r = self.client.post(
                "/api/v1/try",
                json={"text": "It wasn't worked properly.", "lang": "en-US", "data_improvement_consent": True},
            )
        self.assertEqual(r.status_code, 200)
        self.assertIn("didn't work", r.json()["corrected"])

        r = self.client.get("/api/v1/stats")
        self.assertEqual(r.status_code, 200)
        self.assertGreaterEqual(r.json()["total_logs"], 1)

        # Cross-device preferences sync + personal dictionary + /user/stats
        r = self.client.put(
            "/api/v1/preferences",
            headers=headers,
            json={"rules": {"nened": "need"}, "ignored": ["WriteFlow"]},
        )
        self.assertEqual(r.status_code, 200)
        r = self.client.get("/api/v1/preferences", headers=headers)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["rules"].get("nened"), "need")

        r = self.client.post("/api/v1/dictionary", headers=headers, json={"word": "teh"})
        self.assertEqual(r.status_code, 200)
        r = self.client.get("/api/v1/dictionary", headers=headers)
        self.assertEqual(r.status_code, 200)
        self.assertIn("teh", r.json()["words"])

        with patch("app.engine.httpx.AsyncClient.post", new=AsyncMock(side_effect=RuntimeError("offline"))):
            r = self.client.post(
                "/api/v1/check",
                headers=headers,
                json={"text": "We nened teh update.", "mode": "fluent", "fast": True},
            )
        self.assertEqual(r.status_code, 200)
        pref_body = r.json()
        self.assertTrue(any(i.get("rule_id") == "PERSONAL_RULE" and i.get("replacements") == ["need"] for i in pref_body["issues"]))
        self.assertFalse(any(pref_body["original"][i["offset"]:i["offset"] + i["length"]].lower() == "teh" for i in pref_body["issues"]))

        r = self.client.delete("/api/v1/dictionary/teh", headers=headers)
        self.assertEqual(r.status_code, 200)

        r = self.client.post(
            "/api/v1/learn",
            headers=headers,
            json={"original": "fyi check this", "corrected": "Please review this", "mode": "executive"},
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

        r = self.client.get("/api/v1/user/stats", headers=headers)
        self.assertEqual(r.status_code, 200)
        stats_body = r.json()
        self.assertGreaterEqual(stats_body["total_checks"], 1)
        self.assertIn("recurring_patterns", stats_body)
        self.assertIn("top_modes", stats_body)
        self.assertIn("acceptance_rate", stats_body)
        self.assertIn("watch_out_tip", stats_body)
        self.assertTrue(
            any(p["original"] == "kindly revert back" and p["replacement"] == "please reply" for p in stats_body["recurring_patterns"])
        )

        # Revoke consent -> /check should not create log_id
        r = self.client.patch(
            "/api/v1/auth/consent",
            headers=headers,
            json={"data_improvement_consent": False},
        )
        self.assertEqual(r.status_code, 200)
        with patch("app.engine.httpx.AsyncClient.post", new=AsyncMock(side_effect=RuntimeError("offline"))):
            r = self.client.post(
                "/api/v1/check",
                headers=headers,
                json={"text": "Simple clean sentence.", "mode": "concise"},
            )
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()["log_id"])

        # Delete account
        r = self.client.delete("/api/v1/auth/me", headers=headers)
        self.assertEqual(r.status_code, 200)
        r = self.client.post("/api/v1/auth/login", json={"email": email, "password": password})
        self.assertEqual(r.status_code, 401)


if __name__ == "__main__":
    unittest.main()
