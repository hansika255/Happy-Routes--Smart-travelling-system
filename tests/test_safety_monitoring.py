import unittest
from pathlib import Path
import sys
import shutil

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app as app_module


class SafetyMonitoringTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = ROOT_DIR / ".test_tmp"
        self.temp_dir.mkdir(exist_ok=True)
        self.db_path = self.temp_dir / "test_happy_routes.db"
        if self.db_path.exists():
            self.db_path.unlink()
        app_module.DB_PATH = self.db_path
        app_module.SAFETY_PROMPT_INTERVAL_SECONDS = 5
        app_module.SAFETY_RESPONSE_TIMEOUT_SECONDS = 2
        app_module.init_db()
        app_module.app.config["TESTING"] = True
        self.client = app_module.app.test_client()
        self.user_id = self._create_user()

    def tearDown(self):
        if self.db_path.exists():
            self.db_path.unlink()
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _create_user(self):
        conn = app_module.sqlite3.connect(app_module.DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO users
            (full_name, email, username, password, phone, aadhaar,
             guardian_name, guardian_age, guardian_aadhaar, guardian_phone, guardian_email)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Test Traveler",
                "traveler@example.com",
                "traveler",
                "hashed-password",
                "9999999999",
                "123412341234",
                "Guardian",
                45,
                "999988887777",
                "8888888888",
                "guardian@example.com",
            ),
        )
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        return user_id

    def _login_session(self):
        with self.client.session_transaction() as session:
            session["user_id"] = self.user_id
            session["username"] = "traveler"
            session["full_name"] = "Test Traveler"
            session["email"] = "traveler@example.com"

    def test_activation_prompt_response_and_timeout_flow(self):
        self._login_session()

        activated = self.client.post(
            "/api/safety-monitoring/activate",
            json={"stay_name": "Demo Stay", "destination": "kashmir"},
        )
        self.assertEqual(activated.status_code, 200)
        activated_payload = activated.get_json()
        self.assertTrue(activated_payload["success"])
        self.assertTrue(activated_payload["monitoring"]["active"])
        self.assertEqual(activated_payload["monitoring"]["stay_name"], "Demo Stay")

        prompted = self.client.post("/api/safety-monitoring/prompt")
        self.assertEqual(prompted.status_code, 409)

        now = app_module.utcnow()
        app_module.upsert_safety_monitoring_record(
            self.user_id,
            next_prompt_at=app_module.isoformat_or_none(now),
        )

        prompt_started = self.client.post("/api/safety-monitoring/prompt")
        self.assertEqual(prompt_started.status_code, 200)
        prompt_payload = prompt_started.get_json()
        self.assertTrue(prompt_payload["monitoring"]["awaiting_response"])

        responded = self.client.post("/api/safety-monitoring/respond")
        self.assertEqual(responded.status_code, 200)
        respond_payload = responded.get_json()
        self.assertFalse(respond_payload["monitoring"]["awaiting_response"])
        self.assertIsNotNone(respond_payload["monitoring"]["last_safe_at"])

        timeout_calls = []

        def fake_dispatch(user_profile, lat=None, lng=None, accuracy=None, trigger_reason="manual"):
            timeout_calls.append(
                {
                    "user_id": user_profile["id"],
                    "lat": lat,
                    "lng": lng,
                    "accuracy": accuracy,
                    "trigger_reason": trigger_reason,
                }
            )
            return {
                "success": True,
                "message": "SOS alert sent.",
                "team_call": False,
                "team_email": True,
                "guardian_email": True,
                "team_whatsapp": False,
                "user": user_profile["full_name"],
                "guardian": {"name": user_profile["guardian_name"]},
                "location": {"lat": lat, "lng": lng, "accuracy": accuracy},
                "contacts": [],
                "errors": [],
            }

        original_dispatch = app_module.dispatch_sos_alert
        app_module.dispatch_sos_alert = fake_dispatch
        try:
            app_module.upsert_safety_monitoring_record(
                self.user_id,
                is_active=True,
                awaiting_response=True,
                response_deadline_at=app_module.isoformat_or_none(app_module.utcnow() - app_module.timedelta(seconds=1)),
                last_known_latitude=30.7333,
                last_known_longitude=76.7794,
                last_known_accuracy=18,
            )
            timeout_response = self.client.post("/api/safety-monitoring/timeout")
            self.assertEqual(timeout_response.status_code, 200)
            timeout_payload = timeout_response.get_json()
            self.assertTrue(timeout_payload["success"])
            self.assertFalse(timeout_payload["monitoring"]["awaiting_response"])
            self.assertEqual(len(timeout_calls), 1)
            self.assertEqual(timeout_calls[0]["trigger_reason"], "automatic_timeout")
        finally:
            app_module.dispatch_sos_alert = original_dispatch

    def test_logged_in_pages_receive_monitor_script(self):
        self._login_session()
        response = self.client.get("/booking")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn('/static/js/safety-monitor.js', body)


if __name__ == "__main__":
    unittest.main()
