"""CampusTrack backend: a small REST API built with only the Python standard library."""
import json
import math
import os
import re
import secrets
import threading
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

REQUIRED_PERCENT = 75
MAX_BODY = 100 * 1024


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


# ---------------------------------------------------------------- helpers

def clean_text(value, field, max_len):
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, f"{field} is required")
    value = value.strip()
    if len(value) > max_len:
        raise ApiError(400, f"{field} must be at most {max_len} characters")
    return value


def clean_date(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ApiError(400, f"{field} must be a date in YYYY-MM-DD format")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise ApiError(400, f"{field} is not a valid date")
    return value


def days_until(date_text):
    return (datetime.strptime(date_text, "%Y-%m-%d").date() - date.today()).days


def attendance_view(subject):
    attended, total = subject["attended"], subject["total"]
    percent = round(attended * 100 / total, 1) if total else 0.0
    can_miss = 0
    need_to_attend = 0
    if total == 0:
        status = "no-classes"
    elif attended * 100 >= REQUIRED_PERCENT * total:
        status = "safe"
        can_miss = (attended * 100 - REQUIRED_PERCENT * total) // REQUIRED_PERCENT
    else:
        status = "low"
        need_to_attend = math.ceil((REQUIRED_PERCENT * total - attended * 100) / (100 - REQUIRED_PERCENT))
    return {
        "id": subject["id"],
        "name": subject["name"],
        "attended": attended,
        "total": total,
        "percent": percent,
        "status": status,
        "can_miss": can_miss,
        "need_to_attend": need_to_attend,
    }


# ---------------------------------------------------------------- data

def seed():
    today = date.today()
    d = lambda n: (today + timedelta(days=n)).isoformat()
    return {
        "next_id": {"assignment": 5, "subject": 6, "exam": 4},
        "profile": {"name": "Ouseph Joseph", "class_name": "S4 CSE B"},
        "subjects": [
            {"id": 1, "name": "Data Structures and Algorithms", "attended": 21, "total": 24},
            {"id": 2, "name": "Object Oriented Programming (Java)", "attended": 17, "total": 22},
            {"id": 3, "name": "Computer Organization and Architecture", "attended": 14, "total": 20},
            {"id": 4, "name": "Operating Systems Lab", "attended": 9, "total": 10},
            {"id": 5, "name": "DBMS Lab", "attended": 8, "total": 10},
        ],
        "assignments": [
            {"id": 1, "title": "Linked list implementation", "subject": "Data Structures and Algorithms", "due_date": d(2), "done": False},
            {"id": 2, "title": "Java inheritance programs", "subject": "Object Oriented Programming (Java)", "due_date": d(5), "done": False},
            {"id": 3, "title": "SQL queries record", "subject": "DBMS Lab", "due_date": d(-1), "done": False},
            {"id": 4, "title": "Process scheduling report", "subject": "Operating Systems Lab", "due_date": d(-3), "done": True},
        ],
        "exams": [
            {"id": 1, "title": "Series Test 1: Data Structures", "date": d(9)},
            {"id": 2, "title": "Series Test 1: Java", "date": d(12)},
            {"id": 3, "title": "Lab Internal: DBMS", "date": d(20)},
        ],
    }


# ---------------------------------------------------------------- application

class CampusTrackApp:
    """Holds the data, the routes and the login sessions."""

    def __init__(self, env=None):
        env = os.environ if env is None else env
        self.demo_email = env.get("DEMO_EMAIL", "ouseph@example.com").strip().lower()
        self.demo_password = env.get("DEMO_PASSWORD", "campus123")
        self.cors_origin = env.get("CORS_ORIGIN", "")
        self.db = seed()
        self.tokens = set()
        self.lock = threading.Lock()
        self.routes = []
        self._register()

    def route(self, method, pattern, handler, public=False):
        regex = re.compile("^" + re.sub(r"<(\w+)>", r"(?P<\1>[^/]+)", pattern) + "$")
        self.routes.append((method, regex, handler, public))

    def _register(self):
        r = self.route
        r("GET", "/api/health", self.health, public=True)
        r("POST", "/api/auth/login", self.login, public=True)
        r("POST", "/api/auth/logout", self.logout)
        r("GET", "/api/summary", self.summary)
        r("GET", "/api/assignments", self.list_assignments)
        r("POST", "/api/assignments", self.add_assignment)
        r("PATCH", "/api/assignments/<id>", self.update_assignment)
        r("DELETE", "/api/assignments/<id>", self.delete_assignment)
        r("GET", "/api/attendance", self.attendance)
        r("POST", "/api/attendance/subjects", self.add_subject)
        r("POST", "/api/attendance/<id>/mark", self.mark_attendance)
        r("DELETE", "/api/attendance/<id>", self.delete_subject)
        r("GET", "/api/exams", self.list_exams)
        r("POST", "/api/exams", self.add_exam)
        r("DELETE", "/api/exams/<id>", self.delete_exam)

    # ---- dispatch

    def handle(self, method, path, headers, body):
        path = path.rstrip("/") or "/"
        path_matched = False
        for m, regex, handler, public in self.routes:
            match = regex.match(path)
            if not match:
                continue
            path_matched = True
            if m != method:
                continue
            if not public:
                self.require_auth(headers)
            with self.lock:
                return handler(match.groupdict(), body)
        raise ApiError(405 if path_matched else 404, "Method not allowed" if path_matched else "Not found")

    def require_auth(self, headers):
        auth = headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else ""
        if not token or token not in self.tokens:
            raise ApiError(401, "Please log in")

    def find(self, collection, item_id):
        try:
            item_id = int(item_id)
        except ValueError:
            raise ApiError(404, "Not found")
        for item in self.db[collection]:
            if item["id"] == item_id:
                return item
        raise ApiError(404, "Not found")

    def new_id(self, kind):
        value = self.db["next_id"][kind]
        self.db["next_id"][kind] += 1
        return value

    # ---- handlers: general

    def health(self, params, body):
        return 200, {"status": "ok", "service": "campustrack-backend", "time": datetime.now(timezone.utc).isoformat()}

    def login(self, params, body):
        email = str(body.get("email", "")).strip().lower()
        password = str(body.get("password", ""))
        if not email or not password:
            raise ApiError(400, "Email and password are required")
        email_ok = secrets.compare_digest(email.encode(), self.demo_email.encode())
        password_ok = secrets.compare_digest(password.encode(), self.demo_password.encode())
        if not (email_ok and password_ok):
            raise ApiError(401, "Invalid email or password")
        token = secrets.token_hex(24)
        self.tokens.add(token)
        return 200, {"token": token, "user": self.db["profile"]}

    def logout(self, params, body):
        return 204, None

    def summary(self, params, body):
        today = date.today().isoformat()
        pending = [a for a in self.db["assignments"] if not a["done"]]
        overdue = [a for a in pending if a["due_date"] < today]
        due_soon = [a for a in pending if today <= a["due_date"] <= (date.today() + timedelta(days=7)).isoformat()]
        views = [attendance_view(s) for s in self.db["subjects"]]
        attended = sum(s["attended"] for s in self.db["subjects"])
        total = sum(s["total"] for s in self.db["subjects"])
        lowest = min((v for v in views if v["total"]), key=lambda v: v["percent"], default=None)
        upcoming = sorted((e for e in self.db["exams"] if e["date"] >= today), key=lambda e: e["date"])
        next_exam = None
        if upcoming:
            next_exam = {"title": upcoming[0]["title"], "date": upcoming[0]["date"], "days_left": days_until(upcoming[0]["date"])}
        return 200, {
            "profile": self.db["profile"],
            "pending_assignments": len(pending),
            "overdue_assignments": len(overdue),
            "due_this_week": len(due_soon),
            "overall_attendance": round(attended * 100 / total, 1) if total else 0.0,
            "lowest_attendance": lowest,
            "next_exam": next_exam,
            "required_percent": REQUIRED_PERCENT,
        }

    # ---- handlers: assignments

    def list_assignments(self, params, body):
        items = sorted(self.db["assignments"], key=lambda a: (a["done"], a["due_date"]))
        today = date.today().isoformat()
        return 200, {"assignments": [dict(a, overdue=(not a["done"] and a["due_date"] < today)) for a in items]}

    def add_assignment(self, params, body):
        item = {
            "id": self.new_id("assignment"),
            "title": clean_text(body.get("title"), "title", 120),
            "subject": clean_text(body.get("subject"), "subject", 80),
            "due_date": clean_date(body.get("due_date"), "due_date"),
            "done": False,
        }
        self.db["assignments"].append(item)
        return 201, item

    def update_assignment(self, params, body):
        item = self.find("assignments", params["id"])
        if "done" in body:
            if not isinstance(body["done"], bool):
                raise ApiError(400, "done must be true or false")
            item["done"] = body["done"]
        else:
            item["done"] = not item["done"]
        return 200, item

    def delete_assignment(self, params, body):
        self.db["assignments"].remove(self.find("assignments", params["id"]))
        return 204, None

    # ---- handlers: attendance

    def attendance(self, params, body):
        views = [attendance_view(s) for s in self.db["subjects"]]
        attended = sum(s["attended"] for s in self.db["subjects"])
        total = sum(s["total"] for s in self.db["subjects"])
        return 200, {
            "required_percent": REQUIRED_PERCENT,
            "overall_percent": round(attended * 100 / total, 1) if total else 0.0,
            "subjects": views,
        }

    def add_subject(self, params, body):
        subject = {"id": self.new_id("subject"), "name": clean_text(body.get("name"), "name", 80), "attended": 0, "total": 0}
        self.db["subjects"].append(subject)
        return 201, attendance_view(subject)

    def mark_attendance(self, params, body):
        subject = self.find("subjects", params["id"])
        present = body.get("present")
        if not isinstance(present, bool):
            raise ApiError(400, "present must be true or false")
        subject["total"] += 1
        if present:
            subject["attended"] += 1
        return 200, attendance_view(subject)

    def delete_subject(self, params, body):
        self.db["subjects"].remove(self.find("subjects", params["id"]))
        return 204, None

    # ---- handlers: exams

    def list_exams(self, params, body):
        items = sorted(self.db["exams"], key=lambda e: e["date"])
        return 200, {"exams": [dict(e, days_left=days_until(e["date"])) for e in items]}

    def add_exam(self, params, body):
        item = {
            "id": self.new_id("exam"),
            "title": clean_text(body.get("title"), "title", 120),
            "date": clean_date(body.get("date"), "date"),
        }
        self.db["exams"].append(item)
        return 201, dict(item, days_left=days_until(item["date"]))

    def delete_exam(self, params, body):
        self.db["exams"].remove(self.find("exams", params["id"]))
        return 204, None


# ---------------------------------------------------------------- HTTP server

def make_server(host="0.0.0.0", port=5000, env=None):
    app = CampusTrackApp(env)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            print("%s - %s" % (self.address_string(), fmt % args), flush=True)

        def _send(self, status, payload):
            data = b"" if payload is None else json.dumps(payload).encode("utf-8")
            self.send_response(status)
            if app.cors_origin:
                self.send_header("Access-Control-Allow-Origin", app.cors_origin)
                self.send_header("Access-Control-Allow-Methods", "GET,POST,PATCH,DELETE,OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
            if payload is not None:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if data:
                self.wfile.write(data)

        def _read_body(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                raise ApiError(413, "Request body too large")
            if length == 0:
                return {}
            try:
                parsed = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, "Invalid JSON body")
            return parsed if isinstance(parsed, dict) else {}

        def _dispatch(self, method):
            try:
                body = self._read_body() if method in ("POST", "PATCH") else {}
                status, payload = app.handle(method, urlparse(self.path).path, self.headers, body)
                self._send(status, payload)
            except ApiError as err:
                self._send(err.status, {"error": err.message})
            except Exception as err:  # unexpected problem: log it, hide details from the client
                print("Unhandled error:", repr(err), flush=True)
                self._send(500, {"error": "Internal server error"})

        def do_GET(self): self._dispatch("GET")
        def do_POST(self): self._dispatch("POST")
        def do_PATCH(self): self._dispatch("PATCH")
        def do_DELETE(self): self._dispatch("DELETE")

        def do_OPTIONS(self):
            self._send(204, None)

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server
