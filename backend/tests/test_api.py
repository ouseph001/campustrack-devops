import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from app import make_server  # noqa: E402

ENV = {"DEMO_EMAIL": "student@test.local", "DEMO_PASSWORD": "test-pass-1"}


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server("127.0.0.1", 0, ENV)
        cls.base = "http://127.0.0.1:%d" % cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.token = cls.call("POST", "/api/auth/login", {"email": ENV["DEMO_EMAIL"], "password": ENV["DEMO_PASSWORD"]})[1]["token"]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    @classmethod
    def call(cls, method, path, body=None, token="default"):
        headers = {"Content-Type": "application/json"}
        use = cls.token if token == "default" and hasattr(cls, "token") else (None if token == "default" else token)
        if use:
            headers["Authorization"] = "Bearer " + use
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(cls.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req) as res:
                raw = res.read()
                return res.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as err:
            raw = err.read()
            return err.code, (json.loads(raw) if raw else None)

    def test_health_is_public(self):
        status, data = self.call("GET", "/api/health", token=None)
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")

    def test_login_rejects_wrong_password(self):
        status, _ = self.call("POST", "/api/auth/login", {"email": ENV["DEMO_EMAIL"], "password": "nope"}, token=None)
        self.assertEqual(status, 401)

    def test_protected_routes_need_token(self):
        self.assertEqual(self.call("GET", "/api/summary", token=None)[0], 401)
        self.assertEqual(self.call("GET", "/api/summary", token="bad-token")[0], 401)

    def test_assignment_lifecycle(self):
        status, item = self.call("POST", "/api/assignments", {"title": " Lab record ", "subject": "DBMS Lab", "due_date": "2030-01-15"})
        self.assertEqual(status, 201)
        self.assertEqual(item["title"], "Lab record")
        self.assertTrue(self.call("PATCH", "/api/assignments/%d" % item["id"], {"done": True})[1]["done"])
        self.assertEqual(self.call("DELETE", "/api/assignments/%d" % item["id"])[0], 204)
        self.assertEqual(self.call("DELETE", "/api/assignments/%d" % item["id"])[0], 404)

    def test_assignment_validation(self):
        self.assertEqual(self.call("POST", "/api/assignments", {"title": "", "subject": "X", "due_date": "2030-01-01"})[0], 400)
        self.assertEqual(self.call("POST", "/api/assignments", {"title": "A", "subject": "X", "due_date": "2030-13-45"})[0], 400)

    def test_attendance_maths(self):
        _, subject = self.call("POST", "/api/attendance/subjects", {"name": "Test subject"})
        sid = subject["id"]
        for present in (True, True, True, False):  # 3 of 4 = 75 percent exactly
            _, view = self.call("POST", "/api/attendance/%d/mark" % sid, {"present": present})
        self.assertEqual(view["percent"], 75.0)
        self.assertEqual(view["status"], "safe")
        self.assertEqual(view["can_miss"], 0)
        _, view = self.call("POST", "/api/attendance/%d/mark" % sid, {"present": False})  # 3 of 5 = 60 percent
        self.assertEqual(view["status"], "low")
        self.assertEqual(view["need_to_attend"], 3)  # 6 of 8 = 75 percent
        self.assertEqual(self.call("POST", "/api/attendance/%d/mark" % sid, {"present": "yes"})[0], 400)

    def test_exams_and_summary(self):
        status, exam = self.call("POST", "/api/exams", {"title": "Viva", "date": "2030-05-20"})
        self.assertEqual(status, 201)
        self.assertGreater(exam["days_left"], 0)
        _, summary = self.call("GET", "/api/summary")
        self.assertIn("overall_attendance", summary)
        self.assertEqual(summary["profile"]["name"], "Ouseph Joseph")

    def test_unknown_route(self):
        self.assertEqual(self.call("GET", "/api/nothing")[0], 404)


if __name__ == "__main__":
    unittest.main()
